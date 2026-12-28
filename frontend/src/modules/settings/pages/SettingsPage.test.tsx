import { onlineManager } from '@tanstack/react-query'
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { delay, http, HttpResponse } from 'msw'
import { afterEach, beforeEach, expect, test } from 'vitest'

import { getToken, setToken } from '@/shared/api/token'
import { renderSignedIn, USER } from '@/test/renderApp'
import { server } from '@/test/server'

import type { AssistantStatus, Memory } from '../types'

const PASSWORD = 'Password1'

/** A small copy of the API. */
let memories: Memory[]
let status: AssistantStatus | 'broken'
let sent: string[]

beforeEach(() => {
  localStorage.clear()
  delete document.documentElement.dataset.theme
  sent = []
  status = 'connected'
  memories = [
    { id: 1, content: 'I prefer short answers', created_at: '2026-12-01T10:00:00Z' },
    { id: 2, content: 'My projects use Python 3.12', created_at: '2026-12-01T10:00:00Z' },
  ]
})
afterEach(() => {
  setToken(null)
  onlineManager.setOnline(true)
})

function open() {
  const router = renderSignedIn('/settings')
  server.use(
    http.get('/api/assistant/status', () =>
      status === 'broken' ? HttpResponse.error() : HttpResponse.json({ status }),
    ),
    http.get('/api/memories', () => HttpResponse.json(memories)),
    http.delete('/api/memories', () => {
      memories = []
      return HttpResponse.json({ message: 'All memories cleared.' })
    }),
    http.delete<{ id: string }>('/api/memories/:id', ({ params }) => {
      memories = memories.filter((memory) => memory.id !== Number(params.id))
      return HttpResponse.json({ message: 'Memory deleted.' })
    }),
    http.post('/api/auth/logout', ({ request }) => {
      sent.push(`logout ${request.headers.get('Authorization')}`)
      return HttpResponse.json({ message: 'Signed out.' })
    }),
    http.delete<never, { password: string }>('/api/auth/account', async ({ request }) => {
      const { password } = await request.json()
      sent.push('delete account')
      return password === PASSWORD
        ? HttpResponse.json({ message: 'Deleted.' })
        : HttpResponse.json(
            { detail: 'Password is incorrect. Account was not deleted.' },
            { status: 400 },
          )
    }),
  )
  return router
}

const button = (name: string) => screen.findByRole('button', { name })
const click = async (name: string) => userEvent.click(await button(name))
const section = (name: string) => screen.findByRole('region', { name })

test('shows the account and signs out', async () => {
  const router = open()

  expect(await screen.findByText('Signed in on this device')).toBeInTheDocument()
  const main = within(screen.getByRole('main'))
  expect(main.getByText(USER.email)).toBeInTheDocument()
  expect(main.getByText('D')).toBeInTheDocument()
  await click('Sign out')

  await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
  expect(sent).toEqual(['logout Bearer test-token'])
  expect(getToken()).toBeNull()
})

test('signs out when the server can not be reached', async () => {
  const router = open()
  server.use(http.post('/api/auth/logout', () => HttpResponse.error()))

  await click('Sign out')

  await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
  expect(getToken()).toBeNull()
})

test('signs out without internet', async () => {
  const router = open()
  server.use(http.post('/api/auth/logout', () => HttpResponse.error()))
  const signOut = await button('Sign out')
  onlineManager.setOnline(false)

  await userEvent.click(signOut)

  await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
  expect(getToken()).toBeNull()
})

test('signs out when the server does not answer', async () => {
  const router = open()
  server.use(http.post('/api/auth/logout', () => delay('infinite')))

  await click('Sign out')

  await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
  expect(getToken()).toBeNull()
})

test('changes and remembers the theme', async () => {
  open()
  const theme = within(await screen.findByRole('radiogroup', { name: 'Theme' }))
  expect(theme.getByRole('radio', { name: 'System' })).toBeChecked()

  await userEvent.click(theme.getByRole('radio', { name: 'Light' }))
  expect(document.documentElement.dataset.theme).toBe('light')

  await userEvent.click(theme.getByRole('radio', { name: 'Dark' }))
  expect(document.documentElement.dataset.theme).toBe('dark')
  expect(localStorage.getItem('assistant_theme')).toBe('dark')

  await userEvent.click(theme.getByRole('radio', { name: 'System' }))
  expect(document.documentElement.dataset.theme).toBeUndefined()
})

test.each([
  ['connected', 'Connected', 'Replies are generated through the Groq API.'],
  ['mock', 'Test mode', 'Offline test mode. Replies are prepared examples.'],
  ['broken', 'Unknown', 'Replies are generated through the Groq API.'],
] as const)('assistant status: %s', async (answer, label, description) => {
  status = answer
  open()

  const assistant = within(await section('Assistant'))
  expect(await assistant.findByText(label)).toBeInTheDocument()
  expect(assistant.getByText(description)).toBeInTheDocument()
  expect(screen.queryByText('The assistant can’t reach Groq')).not.toBeInTheDocument()
})

test('warns when Groq does not answer, and checks again', async () => {
  status = 'not_connected'
  open()

  const banner = await screen.findByRole('alert')
  expect(banner).toHaveTextContent('The assistant can’t reach Groq')
  expect(screen.getByText('Not connected')).toBeInTheDocument()

  status = 'connected'
  await userEvent.click(within(banner).getByRole('button', { name: 'Try again' }))

  expect(await screen.findByText('Connected')).toBeInTheDocument()
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
})

test('forgets one memory', async () => {
  open()

  await click('Forget: I prefer short answers')

  await waitFor(() => expect(screen.queryByText('I prefer short answers')).not.toBeInTheDocument())
  expect(screen.getByText('My projects use Python 3.12')).toBeInTheDocument()
  expect(memories.map((memory) => memory.id)).toEqual([2])
})

test('keeps a memory that could not be deleted', async () => {
  open()
  server.use(
    http.delete('/api/memories/:id', () =>
      HttpResponse.json({ detail: 'It did not work.' }, { status: 500 }),
    ),
  )

  await click('Forget: I prefer short answers')

  expect(await screen.findByText('It did not work.')).toBeInTheDocument()
  expect(screen.getByText('I prefer short answers')).toBeInTheDocument()
  await waitFor(async () => expect(await button('Forget: I prefer short answers')).toBeEnabled())
})

test('asks before it clears all memories', async () => {
  open()

  await click('Clear all')
  await userEvent.click(
    within(await screen.findByRole('dialog')).getByRole('button', { name: 'Cancel' }),
  )
  expect(memories).toHaveLength(2)

  await click('Clear all')
  await userEvent.click(
    within(await screen.findByRole('dialog')).getByRole('button', { name: 'Clear all' }),
  )
  expect(await screen.findByText(/^Nothing saved yet/)).toBeInTheDocument()
  expect(memories).toEqual([])
  expect(screen.queryByRole('button', { name: 'Clear all' })).not.toBeInTheDocument()
})

test('shows when the memories can not be loaded', async () => {
  open()
  server.use(http.get('/api/memories', () => HttpResponse.json({ detail: 'No.' }, { status: 400 })))

  const banner = await screen.findByRole('alert')
  expect(banner).toHaveTextContent('Your memories can’t be loaded')

  server.use(http.get('/api/memories', () => HttpResponse.json(memories)))
  await userEvent.click(within(banner).getByRole('button', { name: 'Try again' }))
  expect(await screen.findByText('I prefer short answers')).toBeInTheDocument()
})

test('deletes the account only with the right password', async () => {
  const router = open()

  await click('Delete account')
  const field = await screen.findByLabelText('Enter your password to confirm')
  expect(field).toHaveFocus()

  await click('Delete forever')
  expect(screen.getByText('Enter your password.')).toBeInTheDocument()
  expect(sent).toEqual([])

  await userEvent.type(field, 'Wrong123{Enter}')
  expect(
    await screen.findByText('Password is incorrect. Account was not deleted.'),
  ).toBeInTheDocument()
  expect(getToken()).toBe('test-token')

  await userEvent.clear(field)
  await userEvent.type(field, PASSWORD)
  await click('Delete forever')

  expect(await screen.findByText('Account deleted')).toBeInTheDocument()
  await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
  expect(getToken()).toBeNull()
  expect(sent).toHaveLength(2)
})

test('keeps the account', async () => {
  open()

  await click('Delete account')
  await userEvent.type(await screen.findByLabelText('Enter your password to confirm'), PASSWORD)
  await click('Keep account')

  expect(await button('Delete account')).toHaveFocus()
  await click('Delete account')
  expect(await screen.findByLabelText('Enter your password to confirm')).toHaveValue('')
  expect(sent).toEqual([])
})
