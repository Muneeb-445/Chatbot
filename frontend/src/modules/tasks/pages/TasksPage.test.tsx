import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { delay, http, HttpResponse } from 'msw'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'

import { setToken } from '@/shared/api/token'
import { renderSignedIn, USER } from '@/test/renderApp'
import { server } from '@/test/server'

import type { Task } from '../types'

/** A small copy of the tasks API. */
let tasks: Task[]
let sent: { method: string; id?: number; body: Partial<Task> }[]
let onSave: () => Promise<Response | void> | Response | void

function task(id: number, title: string, due_date: string | null, more: Partial<Task> = {}): Task {
  const time = '2026-12-01T10:00:00Z'
  const rest = { description: '', source: 'manual', created_at: time, updated_at: time }
  return { id, title, due_date, status: 'open', ...rest, ...more }
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'], now: new Date(2026, 11, 27, 12) })
  localStorage.clear()
  sent = []
  onSave = () => {}
  tasks = [
    task(1, 'Set up environment', '2026-12-27', { description: 'Use Python 3.12.' }),
    task(2, 'Install libraries', '2026-12-29'),
    task(3, 'Write tests', null),
  ]
})
afterEach(() => {
  setToken(null)
  vi.useRealTimers()
})

function open() {
  const router = renderSignedIn('/tasks')
  server.use(
    http.get('/api/tasks', () => HttpResponse.json(tasks)),
    http.post<never, Partial<Task>>('/api/tasks', async ({ request }) => {
      const body = await request.json()
      sent.push({ method: 'POST', body })
      const refused = await onSave()
      if (refused) return refused
      const created = { ...task(100, '', null), ...body }
      tasks = [created, ...tasks]
      return HttpResponse.json(created, { status: 201 })
    }),
    http.patch<{ id: string }, Partial<Task>>('/api/tasks/:id', async ({ request, params }) => {
      const id = Number(params.id)
      const body = await request.json()
      sent.push({ method: 'PATCH', id, body })
      const refused = await onSave()
      if (refused) return refused
      const found = tasks.find((t) => t.id === id)
      if (!found) return HttpResponse.json({ detail: 'Task not found.' }, { status: 404 })
      const changed = { ...found, ...body }
      tasks = tasks.map((t) => (t.id === id ? changed : t))
      return HttpResponse.json(changed)
    }),
    http.delete<{ id: string }>('/api/tasks/:id', ({ params }) => {
      tasks = tasks.filter((t) => t.id !== Number(params.id))
      return HttpResponse.json({ message: 'Task deleted.' })
    }),
  )
  return router
}

const box = (title: string) => screen.findByRole('checkbox', { name: `Done: ${title}` })
const noBox = (title: string) =>
  waitFor(() =>
    expect(screen.queryByRole('checkbox', { name: `Done: ${title}` })).not.toBeInTheDocument(),
  )
const button = (name: string | RegExp) => screen.getByRole('button', { name })
const show = (name: string) => userEvent.click(screen.getByRole('radio', { name }))
const titles = () => screen.getAllByRole('heading', { level: 3 }).map((h) => h.textContent)

async function choose(title: string, action: 'Edit' | 'Delete') {
  await userEvent.click(await screen.findByRole('button', { name: `Options for ${title}` }))
  await userEvent.click(screen.getByRole('menuitem', { name: action }))
  return within(await screen.findByRole('dialog'))
}

test('shows the tasks in groups', async () => {
  tasks.push(task(4, 'Call the bank', '2026-12-20'))
  open()
  await box('Call the bank')

  expect(screen.getByRole('heading', { name: 'Sunday, 27 December' })).toBeInTheDocument()
  expect(screen.getByText('1 overdue, 1 due today, 2 to come.')).toBeInTheDocument()
  expect(titles()).toEqual(['Overdue', 'Today', 'Upcoming', 'No date'])
  expect(screen.getByRole('group', { name: 'Install libraries' })).toHaveTextContent('29 Dec')
})

test('a tick shows at once and can be taken back in Done', async () => {
  onSave = () => delay(200)
  open()
  await userEvent.click(await box('Write tests'))

  expect(screen.queryByRole('checkbox', { name: 'Done: Write tests' })).not.toBeInTheDocument()
  expect(tasks[2]?.status).toBe('open') // the server does not have it yet

  await show('Done 1')
  const ticked = await box('Write tests')
  expect(ticked).toBeChecked()
  await userEvent.click(ticked)

  await show('Open 3')
  expect(await box('Write tests')).not.toBeChecked()
  await waitFor(() => expect(sent.map(({ body }) => body.status)).toEqual(['done', 'open']))
  expect(screen.getByRole('radio', { name: 'Open 3' })).toBeChecked()
})

test('without a connection, ticks are kept and sent with Try again', async () => {
  onSave = () => HttpResponse.error()
  open()
  await userEvent.click(await box('Write tests'))
  expect(await screen.findByRole('alert')).toHaveTextContent('Changes aren’t saving')
  await userEvent.click(await box('Install libraries'))
  await noBox('Install libraries')
  expect(screen.getByRole('radio', { name: 'Done 2' })).toBeInTheDocument()

  onSave = () => {}
  await userEvent.click(button('Try again'))

  await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument())
  expect(tasks.filter(({ status }) => status === 'done').map(({ id }) => id)).toEqual([2, 3])
  expect(localStorage).toHaveLength(0)
})

test('kept ticks are sent when the page is opened again', async () => {
  const kept = { userId: USER.id, value: { 3: 'done' } }
  localStorage.setItem('assistant_user_unsaved_ticks', JSON.stringify(kept))
  open()

  await box('Install libraries')
  await waitFor(() => expect(tasks[2]?.status).toBe('done'))
  await noBox('Write tests')
  await waitFor(() => expect(localStorage).toHaveLength(0))
})

test('kept ticks of another user are not used', async () => {
  const kept = { userId: 99, value: { 3: 'done' } }
  localStorage.setItem('assistant_user_unsaved_ticks', JSON.stringify(kept))
  open()

  expect(await box('Write tests')).not.toBeChecked()
  await act(() => delay(100))
  expect(sent).toHaveLength(0)
})

test('a tick the server refuses is taken back', async () => {
  open()
  const ticked = await box('Write tests')
  tasks = tasks.filter(({ id }) => id !== 3) // deleted in chat

  await userEvent.click(ticked)

  expect(await screen.findByText('Task not found.')).toBeInTheDocument()
  await noBox('Write tests')
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  expect(localStorage).toHaveLength(0)
})

test('a day shows only its tasks, and a second click all again', async () => {
  open()
  await box('Write tests')
  const tuesday = button('Tuesday, 29 December, 1 open')

  await userEvent.click(tuesday)
  expect(titles()).toEqual(['Tuesday, 29 December'])
  expect(tuesday).toHaveAttribute('aria-pressed', 'true')

  await userEvent.click(button('Monday, 28 December, 0 open'))
  expect(screen.getByText('Nothing to do for Monday, 28 December.')).toBeInTheDocument()

  await userEvent.click(button('Monday, 28 December, 0 open'))
  expect(titles()).toEqual(['Today', 'Upcoming', 'No date'])
})

test('a new task gets the chosen day', async () => {
  open()
  await box('Write tests')
  await userEvent.click(button(/^Tuesday/))
  await userEvent.click(button('New task'))
  const dialog = within(await screen.findByRole('dialog', { name: 'New task' }))
  expect(dialog.getByLabelText('Title')).toHaveFocus()
  expect(dialog.getByLabelText('Date')).toHaveValue('2026-12-29')

  await userEvent.click(dialog.getByRole('button', { name: 'Add task' }))
  expect(dialog.getByLabelText('Title')).toHaveAccessibleDescription('Give the task a title.')
  expect(sent).toHaveLength(0)

  await userEvent.type(dialog.getByLabelText('Title'), 'Buy milk{Enter}')

  expect(await box('Buy milk')).toBeInTheDocument()
  expect(screen.getByText('Task added')).toBeInTheDocument()
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(sent[0]?.body).toEqual({ title: 'Buy milk', description: '', due_date: '2026-12-29' })
})

test('editing can remove the date, and a failed save keeps the text', async () => {
  onSave = () => HttpResponse.error()
  open()
  const dialog = await choose('Set up environment', 'Edit')
  expect(dialog.getByLabelText('Description')).toHaveValue('Use Python 3.12.')
  await userEvent.type(dialog.getByLabelText('Title'), ' now')
  fireEvent.change(dialog.getByLabelText('Date'), { target: { value: '' } })

  await userEvent.click(dialog.getByRole('button', { name: 'Save' }))
  expect(await dialog.findByRole('alert')).toHaveTextContent("Can't reach the server")
  expect(dialog.getByLabelText('Title')).toHaveValue('Set up environment now')

  onSave = () => {}
  await userEvent.click(dialog.getByRole('button', { name: 'Save' }))
  expect(await box('Set up environment now')).toBeInTheDocument()
  expect(tasks[0]?.due_date).toBeNull()
  expect(titles()).toEqual(['Upcoming', 'No date'])
})

test('a half typed date is not saved as no date', async () => {
  open()
  const dialog = await choose('Set up environment', 'Edit')
  const date = dialog.getByLabelText('Date')
  Object.defineProperty(date, 'validity', { value: { badInput: true } })

  await userEvent.click(dialog.getByRole('button', { name: 'Save' }))

  expect(date).toHaveAccessibleDescription('This date is not complete.')
  expect(sent).toHaveLength(0)
})

test('deleting asks first', async () => {
  open()
  const dialog = await choose('Write tests', 'Delete')
  expect(tasks).toHaveLength(3)

  await userEvent.click(dialog.getByRole('button', { name: 'Delete task' }))

  expect(await screen.findByText('Task deleted')).toBeInTheDocument()
  await noBox('Write tests')
  expect(tasks).toHaveLength(2)
})

test('the page changes at midnight', async () => {
  open()
  await box('Set up environment')

  vi.setSystemTime(new Date(2026, 11, 28, 0, 0, 5))
  act(() => void document.dispatchEvent(new Event('visibilitychange')))

  expect(screen.getByRole('heading', { name: 'Monday, 28 December' })).toBeInTheDocument()
  expect(titles()).toEqual(['Overdue', 'Upcoming', 'No date'])
})

test('without tasks', async () => {
  tasks = []
  open()

  expect(await screen.findByText('Nothing on your plate')).toBeInTheDocument()
  expect(screen.getByText('A clear day. What would you like to get done?')).toBeInTheDocument()
  expect(screen.queryByRole('radiogroup')).not.toBeInTheDocument()
})

test('while loading, and when loading fails', async () => {
  open()
  server.use(
    http.get(
      '/api/tasks',
      async () => {
        await delay(100)
        return HttpResponse.json({ detail: 'x' }, { status: 400 })
      },
      { once: true },
    ),
  )
  expect(await screen.findByText('Getting your list ready.')).toBeInTheDocument()

  expect(await screen.findByRole('alert')).toHaveTextContent('Your tasks can’t be loaded')
  await userEvent.click(button('Try again'))
  expect(await box('Write tests')).toBeInTheDocument()
})
