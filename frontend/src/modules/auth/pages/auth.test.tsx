import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { delay, http, HttpResponse } from 'msw'
import { afterEach, expect, test } from 'vitest'

import { getToken, setToken } from '@/shared/api/token'
import { renderApp, USER } from '@/test/renderApp'
import { server } from '@/test/server'

afterEach(() => setToken(null))

const ACCEPTED = { access_token: 'new-token', token_type: 'bearer', email: USER.email, user: USER }

const heading = (name: string) => screen.findByRole('heading', { level: 1, name })
const field = (label: string) => screen.getByLabelText(label)
const button = (name: string) => screen.getByRole('button', { name })

/** Answer one of the two requests, and remember what was sent. */
function fakeAuth(path: 'login' | 'register', answer: () => Response) {
  const sent: unknown[] = []
  server.use(
    http.post(`/api/auth/${path}`, async ({ request }) => {
      sent.push(await request.json())
      await delay(20)
      return answer()
    }),
    http.get('/api/conversations', () => HttpResponse.json([])),
  )
  return sent
}

const refuse = (status: number, detail: unknown) => () => HttpResponse.json({ detail }, { status })

async function fillLogin(password = 'Password1') {
  await heading('Welcome back')
  await userEvent.type(field('Email'), USER.email)
  await userEvent.type(field('Password'), password)
}

async function fillRegister(password = 'Password1', confirmation = password) {
  await heading('Create your account')
  await userEvent.type(field('Email'), USER.email)
  await userEvent.type(field('Password'), password)
  await userEvent.type(field('Confirm password'), confirmation)
}

test('signing in opens the page that was asked for', async () => {
  const sent = fakeAuth('login', () => HttpResponse.json(ACCEPTED))
  const router = renderApp('/notes/7?x=1')
  await fillLogin()

  await userEvent.keyboard('{Enter}')

  expect(await heading('Notes')).toBeInTheDocument()
  expect(router.state.location).toMatchObject({ pathname: '/notes/7', search: '?x=1' })
  expect(sent).toEqual([{ email: USER.email, password: 'Password1' }])
  expect(getToken()).toBe('new-token')
})

test('creating an account keeps the page that was asked for', async () => {
  const sent = fakeAuth('register', () => HttpResponse.json(ACCEPTED, { status: 201 }))
  const router = renderApp('/tasks')
  await heading('Welcome back')
  await userEvent.click(screen.getByRole('link', { name: 'Create an account' }))
  await fillRegister()

  await userEvent.click(button('Create account'))

  expect(await heading('Tasks')).toBeInTheDocument()
  expect(router.state.location.pathname).toBe('/tasks')
  expect(sent).toEqual([{ email: USER.email, password: 'Password1' }])
})

test.each([
  [
    'wrong password',
    refuse(401, 'Incorrect email or password.'),
    'That email and password don’t match. Check both and try again.',
  ],
  ['too many attempts', refuse(429, 'Please wait 15 minutes.'), 'Please wait 15 minutes.'],
  [
    'no connection',
    () => HttpResponse.error(),
    "Can't reach the server. Check your connection and try again.",
  ],
])('sign in, %s: says so and can be tried again', async (_, answer, message) => {
  fakeAuth('login', answer)
  renderApp('/login')
  await fillLogin()

  await userEvent.click(button('Sign in'))

  expect(await screen.findByRole('alert')).toHaveTextContent(message)
  expect(field('Email')).toHaveValue(USER.email)
  expect(getToken()).toBeNull()

  fakeAuth('login', () => HttpResponse.json(ACCEPTED))
  await userEvent.click(button('Sign in'))
  expect(await heading('New chat')).toBeInTheDocument()
})

test.each([
  ['an email that is used', refuse(400, 'This email already exists.'), 'This email already exists.'],
  [
    'invalid input',
    refuse(422, [{ loc: ['body', 'email'], msg: 'Value error, Please enter a valid email address.' }]),
    'Please enter a valid email address.',
  ],
])('create account, %s: shows the text of the server', async (_, answer, message) => {
  fakeAuth('register', answer)
  renderApp('/register')
  await fillRegister()

  await userEvent.click(button('Create account'))

  expect(await screen.findByRole('alert')).toHaveTextContent(message)
})

test('a double click sends one request', async () => {
  const sent = fakeAuth('login', refuse(401, 'no'))
  renderApp('/login')
  await fillLogin()

  await userEvent.dblClick(button('Sign in'))

  expect(button('Sign in')).toBeDisabled()
  await screen.findByRole('alert')
  expect(button('Sign in')).toBeEnabled()
  expect(sent).toHaveLength(1)
})

test('empty fields are not sent', async () => {
  const sent = fakeAuth('login', refuse(401, 'no'))
  renderApp('/login')
  await heading('Welcome back')

  await userEvent.click(button('Sign in'))

  expect(field('Email')).toHaveAccessibleDescription('Enter your email.')
  expect(field('Password')).toHaveAccessibleDescription('Enter your password.')
  expect(sent).toHaveLength(0)
})

test('different passwords are not sent, and the text goes away when they match', async () => {
  const sent = fakeAuth('register', refuse(400, 'no'))
  renderApp('/register')
  await fillRegister('Password1', 'Password')
  expect(field('Confirm password')).not.toHaveAccessibleDescription()

  await userEvent.click(button('Create account'))
  expect(field('Confirm password')).toHaveAccessibleDescription('The passwords are different.')

  await userEvent.type(field('Confirm password'), '1')
  expect(field('Confirm password')).not.toHaveAccessibleDescription()
  expect(sent).toHaveLength(0)
})

test('each password rule gets its tick while typing', async () => {
  const sent = fakeAuth('register', refuse(400, 'no'))
  renderApp('/register')
  await heading('Create your account')
  const ticks = () =>
    screen
      .getAllByRole('listitem')
      .filter((item) => item.querySelector('[aria-label="Done:"]'))
      .map((item) => item.textContent)
  expect(ticks()).toEqual([])

  await userEvent.type(field('Password'), 'abc')
  expect(ticks()).toEqual(['A letter'])
  await userEvent.type(field('Password'), '1')
  expect(ticks()).toEqual(['A letter', 'A number'])

  await userEvent.type(field('Email'), USER.email)
  await userEvent.type(field('Confirm password'), 'abc1')
  await userEvent.click(button('Create account'))
  expect(field('Password')).toBeInvalid()
  expect(sent).toHaveLength(0)

  await userEvent.type(field('Password'), '2345')
  await waitFor(() => expect(ticks()).toHaveLength(3))
})

test('password managers get the right hints', async () => {
  const router = renderApp('/login')
  await heading('Welcome back')
  expect(field('Email')).toHaveAttribute('autocomplete', 'username')
  expect(field('Password')).toHaveAttribute('autocomplete', 'current-password')

  await router.navigate('/register')
  await heading('Create your account')
  expect(field('Password')).toHaveAttribute('autocomplete', 'new-password')
  expect(field('Confirm password')).toHaveAttribute('autocomplete', 'new-password')
})

test.each([
  ['/login', 'Welcome back'],
  ['/register', 'Create your account'],
])('%s has a way back to the page for visitors', async (path, title) => {
  const router = renderApp(path)
  await heading(title)
  expect(screen.getByRole('link', { name: /^Personal Assistant/ })).toHaveAttribute('href', '/')

  await userEvent.click(screen.getByRole('link', { name: 'Home' }))

  expect(await heading('Ask once. Consider it done.')).toBeInTheDocument()
  expect(router.state.location.pathname).toBe('/')
})
