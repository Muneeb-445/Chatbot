import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { afterEach, expect, test, vi } from 'vitest'

import { getToken, setToken } from '@/shared/api/token'
import { renderApp, renderSignedIn, USER } from '@/test/renderApp'
import { server } from '@/test/server'

afterEach(() => {
  setToken(null)
  vi.useRealTimers()
})

const heading = (name: string) => screen.findByRole('heading', { level: 1, name })

test.each([
  ['/', 'New chat'],
  ['/tasks', 'Tasks'],
  ['/notes', 'Notes'],
  ['/notes/7', 'Notes'],
  ['/documents', 'Documents'],
  ['/settings', 'Settings'],
])('%s opens its page', async (path, title) => {
  renderSignedIn(path)

  expect(await heading(title)).toBeInTheDocument()
  await waitFor(() => expect(document.title).toBe(`${title} · Personal Assistant`))
})

test('visitors sign in first and then see the page they asked for', async () => {
  const router = renderApp('/notes/7?x=1')
  expect(await heading('Welcome back')).toBeInTheDocument()
  expect(router.state.location).toMatchObject({
    pathname: '/login',
    state: { from: '/notes/7?x=1' },
  })
})

test('signed-in users do not see the sign-in page', async () => {
  const router = renderSignedIn('/login')

  expect(await heading('New chat')).toBeInTheDocument()
  expect(router.state.location.pathname).toBe('/chat')
})

test('the sidebar opens pages and marks the open one', async () => {
  renderSignedIn('/chat')
  await heading('New chat')
  const sidebar = within(screen.getByRole('complementary'))
  expect(sidebar.getByRole('link', { name: 'Chat' })).toHaveAttribute('aria-current', 'page')

  await userEvent.click(sidebar.getByRole('link', { name: 'Tasks' }))

  expect(await heading('Tasks')).toBeInTheDocument()
  expect(sidebar.getByRole('link', { name: 'Tasks' })).toHaveAttribute('aria-current', 'page')
  expect(sidebar.getByRole('link', { name: 'Chat' })).not.toHaveAttribute('aria-current')
  expect(sidebar.getByRole('link', { name: USER.email })).toHaveAttribute('href', '/settings')
})

test('the keyboard can skip the sidebar', async () => {
  const user = userEvent.setup()
  renderSignedIn('/tasks')
  await heading('Tasks')

  await user.tab()
  expect(screen.getByRole('button', { name: 'Skip to content' })).toHaveFocus()
  await user.keyboard('{Enter}')
  expect(screen.getByRole('main')).toHaveFocus()
  await user.tab()
  expect(screen.getByRole('button', { name: 'New task' })).toHaveFocus()
})

test('an expired session goes to sign in and removes the data of the user', async () => {
  let expired = false
  renderSignedIn('/tasks')
  server.use(
    http.get('/api/conversations', () =>
      expired
        ? HttpResponse.json({ detail: 'no' }, { status: 401 })
        : HttpResponse.json([{ id: 5, title: 'Private chat', created_at: '', updated_at: '' }]),
    ),
  )
  expect(await screen.findByRole('link', { name: 'Private chat' })).toBeInTheDocument()

  expired = true
  vi.useFakeTimers({ toFake: ['Date'], now: Date.now() + 60_000 }) // the list is old by now
  act(() => window.dispatchEvent(new Event('visibilitychange'))) // the user returns to the tab

  expect(await heading('Welcome back')).toBeInTheDocument()
  expect(screen.queryByText('Private chat')).not.toBeInTheDocument()
  expect(getToken()).toBeNull()
})

test('an old token at the start goes to sign in', async () => {
  setToken('old')
  server.use(http.get('/api/auth/me', () => HttpResponse.json({ detail: 'no' }, { status: 401 })))
  renderApp('/tasks')

  expect(await heading('Welcome back')).toBeInTheDocument()
  expect(getToken()).toBeNull()
})

test('a server that is down does not sign the user out', async () => {
  renderSignedIn('/tasks')
  server.use(http.get('/api/auth/me', () => HttpResponse.error(), { once: true }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Can’t reach the server')
  expect(getToken()).toBe('test-token')

  await userEvent.click(screen.getByRole('button', { name: 'Try again' }))

  expect(await heading('Tasks')).toBeInTheDocument()
})

test('unknown addresses have a friendly page', async () => {
  renderApp('/nonsense')

  expect(await screen.findByText('There is nothing here')).toBeInTheDocument()
})
