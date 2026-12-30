import { act, fireEvent, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'

import { setToken } from '@/shared/api/token'
import { renderApp, renderSignedIn } from '@/test/renderApp'

const matchMedia = window.matchMedia

function setReducedMotion() {
  vi.stubGlobal('matchMedia', (query: string) => ({
    matches: query.includes('prefers-reduced-motion'),
    addEventListener() {},
    removeEventListener() {},
  }))
}

beforeEach(() => localStorage.clear())
afterEach(() => {
  setToken(null)
  vi.useRealTimers()
  vi.stubGlobal('matchMedia', matchMedia)
  delete document.documentElement.dataset.theme
})

const opened = () => screen.findByRole('heading', { level: 1, name: 'Ask once. Consider it done.' })
const agent = () => within(screen.getByRole('region', { name: /^One request/ }))
const click = (name: string | RegExp) => userEvent.click(screen.getByRole('button', { name }))

test('visitors see it, and can sign in or create an account', async () => {
  const router = renderApp('/')
  await opened()

  expect(screen.getByRole('link', { name: 'Sign in' })).toHaveAttribute('href', '/login')
  const [create] = screen.getAllByRole('link', { name: 'Create your account' })
  await userEvent.click(create!)

  expect(router.state.location.pathname).toBe('/register')
})

test('signed-in users go to the app', async () => {
  const router = renderSignedIn('/')

  expect(await screen.findByRole('heading', { level: 1, name: 'New chat' })).toBeInTheDocument()
  expect(router.state.location.pathname).toBe('/chat')
})

test('it is dark, and gives the theme of the visitor back', async () => {
  localStorage.setItem('assistant_theme', 'light')
  renderApp('/')
  await opened()
  expect(document.documentElement.dataset.theme).toBe('dark')

  await userEvent.click(screen.getByRole('link', { name: 'Sign in' }))

  await screen.findByRole('heading', { name: 'Welcome back' })
  expect(document.documentElement.dataset.theme).toBe('light')
  expect(localStorage.getItem('assistant_theme')).toBe('light')
})

test('the agent works through a goal, and can be paused', async () => {
  renderApp('/')
  await opened()
  vi.useFakeTimers()
  const press = (name: string) => fireEvent.click(agent().getByRole('button', { name }))
  const pass = async (ms: number) => {
    for (let t = 0; t < ms; t += 100) await act(() => vi.advanceTimersByTimeAsync(100))
  }

  press('Start my Python project')
  expect(agent().getByText('Working on it')).toBeInTheDocument()
  await pass(900)
  expect(agent().getByText('Recall how you like to work')).toBeInTheDocument()

  press('Pause')
  await pass(5000)
  expect(agent().getByText('Step 1 of 5')).toBeInTheDocument()

  press('Continue')
  await pass(13_000)
  expect(agent().getByText('Step 5 of 5')).toBeInTheDocument()
  expect(agent().getByRole('list', { name: 'Made so far' })).toHaveTextContent('1 note read4 tasks')
  expect(agent().getByRole('button', { name: 'Run it again' })).toBeInTheDocument()
})

test('with reduced motion everything is finished from the start', async () => {
  setReducedMotion()
  renderApp('/')
  await opened()

  expect(agent().getByText('Step 6 of 6')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Play the examples' })).toBeInTheDocument()

  await userEvent.click(agent().getByRole('button', { name: 'Get me ready for the policy meeting' }))
  expect(agent().getByText(/^You’re ready/)).toBeInTheDocument()
  await userEvent.click(agent().getByRole('button', { name: /^Search your notes/ }))
  expect(agent().getByText('Step 2 of 6')).toBeInTheDocument()
})

test('the feature cards work', async () => {
  renderApp('/')
  await opened()

  await click('p. 8')
  expect(screen.getByRole('button', { name: 'p. 8' })).toHaveAttribute('aria-pressed', 'true')
  await userEvent.click(screen.getByRole('checkbox', { name: 'Write unit tests' }))
  expect(screen.getByRole('checkbox', { name: 'Write unit tests' })).toBeChecked()
  await click(/Try another search/)
  expect(screen.getByText('Use 3.12 and pin versions')).toBeInTheDocument()
  await click(/^Gemini 3.5/)
  expect(screen.getByRole('button', { name: /^Gemini 3.5/ })).toHaveAttribute('aria-pressed', 'true')
  await click('Move them all to next week')
  expect(screen.getByRole('button', { name: 'Undo that' })).toBeInTheDocument()
  await click('Keep')
  expect(screen.getByText(/All 3 notes kept/)).toBeInTheDocument()
  await click('Saved. Forget it?')
  expect(screen.getByRole('button', { name: 'Forgotten. Bring it back?' })).toBeInTheDocument()
  const slider = screen.getByRole('slider', { name: /dark and the light theme/ })
  fireEvent.change(slider, { target: { value: '20' } })
  expect(slider).toHaveValue('20')
})

test('only one technology is turned over at a time', async () => {
  renderApp('/')
  await opened()

  await click('FastAPI, Server')
  expect(screen.getByRole('button', { name: /^FastAPI: The Python server/ })).toBeInTheDocument()
  await click('Redis, Limits')

  expect(screen.getByRole('button', { name: /^Redis: / })).toHaveAttribute('aria-expanded', 'true')
  expect(screen.getByRole('button', { name: 'FastAPI, Server' })).toBeInTheDocument()
})
