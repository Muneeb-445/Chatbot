import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { delay, http, HttpResponse } from 'msw'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'

import { setToken } from '@/shared/api/token'
import { renderSignedIn } from '@/test/renderApp'
import { server } from '@/test/server'

import type { Note, NoteText } from '../types'

/** A small copy of the notes API. */
let notes: Note[]
let sent: { method: string; id?: number; body: Partial<NoteText> }[]
let clock: number
/** What happens to a save before it reaches the notes. */
let onSave: (body: Partial<NoteText>) => Promise<Response | void> | Response | void

function note(id: number, title: string, body = '', day = 20): Note {
  const date = `2026-12-${day}T10:00:00Z`
  return { id, title, body, tags: '', created_at: date, updated_at: date }
}

const now = () => new Date(Date.UTC(2026, 11, 27, 10) + ++clock * 1000).toISOString()
const newestFirst = () => notes.toSorted((a, b) => b.updated_at.localeCompare(a.updated_at))

beforeEach(() => {
  sent = []
  clock = 0
  onSave = () => {}
  notes = [
    note(1, 'Refund policy questions', '\nTo settle first:\nWho approves?', 27),
    note(2, 'Python project setup', 'Use Python 3.12.', 26),
  ]
})
afterEach(() => {
  setToken(null)
  vi.restoreAllMocks()
})

function open(path = '/notes') {
  const router = renderSignedIn(path)
  server.use(
    http.get('/api/notes', () => HttpResponse.json(newestFirst())),
    http.post<never, NoteText>('/api/notes', async ({ request }) => {
      const body = await request.json()
      sent.push({ method: 'POST', body })
      const refused = await onSave(body)
      if (refused) return refused
      const created = { ...note(100 + notes.length, ''), ...body, updated_at: now() }
      notes.push(created)
      return HttpResponse.json(created, { status: 201 })
    }),
    http.patch<{ id: string }, Partial<NoteText>>('/api/notes/:id', async ({ request, params }) => {
      const id = Number(params.id)
      const body = await request.json()
      sent.push({ method: 'PATCH', id, body })
      const refused = await onSave(body)
      if (refused) return refused
      const found = notes.find((n) => n.id === id)
      if (!found) return HttpResponse.json({ detail: 'Note not found.' }, { status: 404 })
      Object.assign(found, body, { updated_at: now() })
      return HttpResponse.json(found)
    }),
    http.delete<{ id: string }>('/api/notes/:id', ({ params }) => {
      notes = notes.filter((n) => n.id !== Number(params.id))
      return HttpResponse.json({ message: 'Note deleted.' })
    }),
  )
  return router
}

const text = () => screen.findByRole('textbox', { name: 'Text' })
const title = () => screen.findByRole('textbox', { name: 'Title' })
const row = (name: RegExp) => screen.findByRole('link', { name })
const newNote = async () =>
  userEvent.click(await screen.findByRole('button', { name: 'New note' }))

test('lists the notes and opens the newest', async () => {
  const router = open()

  const first = await row(/^Refund policy questions/)
  expect(first).toHaveTextContent('27 Dec')
  expect(first).toHaveTextContent('To settle first:')
  await waitFor(() => expect(first).toHaveAttribute('aria-current', 'page'))
  expect(router.state.location.pathname).toBe('/notes/1')
  expect(await text()).toHaveValue('\nTo settle first:\nWho approves?')
  expect(screen.getByText('Edited 27 Dec')).toBeInTheDocument()
})

test('on a phone the list comes first', async () => {
  vi.spyOn(window, 'matchMedia').mockReturnValue({
    matches: true,
    addEventListener() {},
    removeEventListener() {},
  } as unknown as MediaQueryList)
  const router = open()

  await userEvent.click(await row(/^Python/))
  expect(router.state.location.pathname).toBe('/notes/2')

  await userEvent.click(screen.getByRole('link', { name: 'Back to all notes' }))
  expect(router.state.location.pathname).toBe('/notes')
  expect(screen.queryByRole('textbox', { name: 'Text' })).not.toBeInTheDocument()
})

test('saves only what changed, after typing stops', async () => {
  open('/notes/2')

  await userEvent.type(await text(), ' And uv.')

  expect(screen.getByText('Saving')).toBeInTheDocument()
  expect(sent).toHaveLength(0)
  expect(await screen.findByText('Edited 27 Dec')).toBeInTheDocument()
  expect(sent).toEqual([{ method: 'PATCH', id: 2, body: { body: 'Use Python 3.12. And uv.' } }])
  // The note is now the last edited one
  const list = within(screen.getByRole('main')).getAllByRole('listitem')
  expect(list[0]).toHaveTextContent('Use Python 3.12. And uv.')
})

test('typing and quickly opening another note loses nothing', async () => {
  onSave = () => delay(100)
  open('/notes/2')
  await userEvent.type(await text(), ' Quick!')

  await userEvent.click(await row(/^Refund/))
  await waitFor(async () => expect(await title()).toHaveValue('Refund policy questions'))
  await userEvent.click(await row(/^Python/)) // back before the save is done

  expect(await text()).toHaveValue('Use Python 3.12. Quick!')
  await waitFor(() => expect(notes[1]?.body).toBe('Use Python 3.12. Quick!'))
  expect(sent).toHaveLength(1)
})

test('leaving the page saves too', async () => {
  open('/notes/2')
  await userEvent.type(await text(), ' Bye.')

  await userEvent.click(within(screen.getByRole('complementary')).getByText('Tasks'))

  await waitFor(() => expect(notes[1]?.body).toBe('Use Python 3.12. Bye.'))
})

test('hiding the browser tab saves at once', async () => {
  open('/notes/2')
  await userEvent.type(await text(), '!')

  vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('hidden')
  act(() => void document.dispatchEvent(new Event('visibilitychange')))

  await waitFor(() => expect(sent).toHaveLength(1), { timeout: 500 })
})

test('saves of one note never overlap, and the last text wins', async () => {
  let running = 0
  let most = 0
  onSave = async () => {
    most = Math.max(most, ++running)
    await delay(1500) // slower than the pause that starts the next save
    running--
  }
  open('/notes/2')
  const field = await text()

  fireEvent.change(field, { target: { value: 'one' } })
  await waitFor(() => expect(sent).toHaveLength(1))
  fireEvent.change(field, { target: { value: 'two' } })

  await waitFor(() => expect(notes[1]?.body).toBe('two'))
  expect(sent.map(({ body }) => body.body)).toEqual(['one', 'two'])
  expect(most).toBe(1)
})

test('a new note is created with the first text and keeps the cursor', async () => {
  const router = open()
  await newNote()
  expect(await title()).toHaveFocus()
  expect(screen.getByText('New note', { selector: 'p' })).toBeInTheDocument()
  const field = await text()

  await userEvent.type(field, 'Buy milk')
  await waitFor(() => expect(router.state.location.pathname).toBe('/notes/102'))

  expect(sent).toEqual([
    { method: 'POST', body: { title: 'Untitled note', body: 'Buy milk', tags: '' } },
  ])
  expect(field).toBeInTheDocument()
  expect(field).toHaveFocus()
  const newRow = await row(/^Untitled note/)
  await waitFor(() => expect(newRow).toHaveAttribute('aria-current', 'page'))

  await userEvent.type(field, ' and bread')
  await waitFor(() => expect(sent[1]?.id).toBe(102))
  expect(notes).toHaveLength(3)
})

test('an empty new note is not created', async () => {
  open()
  await newNote()
  await userEvent.type(await text(), '  ')

  await userEvent.click(await row(/^Python/))

  await waitFor(async () => expect(await text()).toHaveValue('Use Python 3.12.'))
  expect(sent).toHaveLength(0)
})

test('New note, while the last new note is being created, opens an empty one', async () => {
  onSave = () => delay(100)
  open()
  await newNote()
  await userEvent.type(await title(), 'First')

  await newNote()
  expect(await title()).toHaveValue('')
  await userEvent.type(await title(), 'Second')

  await waitFor(() => expect(notes.map((n) => n.title).slice(2)).toEqual(['First', 'Second']))
})

test('a save that fails keeps the text and can be tried again', async () => {
  onSave = () => HttpResponse.error()
  open('/notes/2')
  await userEvent.type(await text(), ' More.')

  const alert = await screen.findByRole('alert')
  expect(alert).toHaveTextContent("Not savedCan't reach the server.")
  const closing = new Event('beforeunload', { cancelable: true })
  window.dispatchEvent(closing)
  expect(closing.defaultPrevented).toBe(true)

  // The text is still there after looking at another note
  await userEvent.click(await row(/^Refund/))
  await userEvent.click(await row(/^Python/))
  expect(await text()).toHaveValue('Use Python 3.12. More.')

  onSave = () => {}
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
  await waitFor(() => expect(notes[1]?.body).toBe('Use Python 3.12. More.'))
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
})

test('a new note that fails after it was left comes back with New note', async () => {
  onSave = () => HttpResponse.error()
  open()
  await newNote()
  await userEvent.type(await title(), 'Precious')
  await userEvent.click(await row(/^Python/))
  expect(await screen.findByText(/Your new note was not saved/)).toBeInTheDocument()

  onSave = () => {}
  await newNote()
  expect(await title()).toHaveValue('Precious')
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }))

  await waitFor(() => expect(notes.at(-1)?.title).toBe('Precious'))
})

test('a note that was deleted elsewhere can be kept as a new one', async () => {
  const router = open('/notes/2')
  const field = await text()
  notes = notes.filter((n) => n.id !== 2)
  await userEvent.type(field, ' More.')
  expect(await screen.findByRole('alert')).toHaveTextContent('was deleted')

  await userEvent.click(screen.getByRole('button', { name: 'Try again' }))

  await waitFor(() => expect(router.state.location.pathname).toBe('/notes/101'))
  expect(notes.at(-1)).toMatchObject({
    title: 'Python project setup',
    body: 'Use Python 3.12. More.',
  })
})

test('a note that is too long is not sent', async () => {
  open('/notes/2')
  fireEvent.change(await text(), { target: { value: 'x'.repeat(20_001) } })

  expect(await screen.findByRole('alert')).toHaveTextContent('20,000 characters')
  expect(sent).toHaveLength(0)
})

test('unsaved text of one user is never sent for the next', async () => {
  open('/notes/2')
  await userEvent.type(await text(), ' Secret')

  setToken('token-of-the-next-user')
  await userEvent.click(await row(/^Refund/))
  await act(() => delay(1200))

  expect(sent).toHaveLength(0)
})

test('a change by the assistant appears, but not over unsaved text', async () => {
  open('/notes/2')
  const field = await text()
  const comeBack = async (later: number) => {
    vi.useFakeTimers({ toFake: ['Date'], now: Date.now() + later })
    act(() => void window.dispatchEvent(new Event('visibilitychange')))
    await act(() => delay(100))
    vi.useRealTimers()
  }

  Object.assign(notes[1]!, { body: 'From chat', updated_at: now() })
  await comeBack(60_000)
  expect(field).toHaveValue('From chat')

  onSave = () => HttpResponse.error()
  fireEvent.change(field, { target: { value: 'Mine' } })
  Object.assign(notes[1]!, { body: 'From chat again', updated_at: now() })
  await comeBack(120_000)
  expect(field).toHaveValue('Mine')
})

test('deleting asks first', async () => {
  const router = open('/notes/1')
  await text()
  await userEvent.click(screen.getByRole('button', { name: 'Options for this note' }))
  await userEvent.click(screen.getByRole('menuitem', { name: 'Delete' }))
  const dialog = await screen.findByRole('dialog')
  expect(dialog).toHaveTextContent('"Refund policy questions" will be removed.')
  expect(notes).toHaveLength(2)

  await userEvent.click(within(dialog).getByRole('button', { name: 'Delete note' }))

  expect(await screen.findByText('Note deleted')).toBeInTheDocument()
  await waitFor(() => expect(router.state.location.pathname).toBe('/notes/2'))
  expect(screen.queryByRole('link', { name: /^Refund/ })).not.toBeInTheDocument()
  expect(notes).toHaveLength(1)
})

test('search shows the matches, and ignores the answer to an older text', async () => {
  open()
  const asked: string[] = []
  server.use(
    http.get('/api/notes/search', async ({ request }) => {
      const q = new URL(request.url).searchParams.get('q')!
      asked.push(q)
      if (q === 'refund') await delay(600)
      const hits = { refund: [notes[0]], python: [notes[1]] }[q] ?? []
      return HttpResponse.json(hits.map((hit) => ({ ...hit, score: 0.5 })))
    }),
  )
  const search = await screen.findByRole('searchbox', { name: 'Search by meaning' })

  await userEvent.type(search, 'refund')
  await waitFor(() => expect(asked).toEqual(['refund'])) // one request, not one per letter
  await userEvent.clear(search)
  await userEvent.type(search, 'python')

  const names = () =>
    screen.getAllByRole('link', { name: /Dec/ }).map((link) => link.firstChild?.textContent)
  await waitFor(() => expect(names()).toEqual(['Python project setup']))
  await act(() => delay(500))
  expect(names()).toEqual(['Python project setup'])

  await userEvent.clear(search)
  await userEvent.type(search, 'zzz')
  expect(await screen.findByText('No notes matched your search.')).toBeInTheDocument()
  await userEvent.clear(search)
  expect(names()).toHaveLength(2)
})

test('when search fails, all notes are shown', async () => {
  open()
  server.use(http.get('/api/notes/search', () => HttpResponse.json({}, { status: 500 })))

  await userEvent.type(await screen.findByRole('searchbox'), 'refund')

  expect(await screen.findByRole('alert')).toHaveTextContent('Search is unavailable')
  expect(await row(/^Refund/)).toBeInTheDocument()
  expect(await row(/^Python/)).toBeInTheDocument()

  server.use(http.get('/api/notes/search', () => HttpResponse.json([notes[0]])))
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
  await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument())
  expect(screen.queryByRole('link', { name: /^Python/ })).not.toBeInTheDocument()
})

test('shows what to do when there are no notes', async () => {
  notes = []
  open()

  expect(await screen.findByText('Write it down. Find it later.')).toBeInTheDocument()
  await newNote()
  expect(await title()).toHaveFocus()
})

test('an address of a note that does not exist', async () => {
  open('/notes/999')

  expect(await screen.findByText('This note is gone')).toBeInTheDocument()
})

test('when the notes cannot be loaded, it can be tried again', async () => {
  open()
  server.use(
    http.get('/api/notes', () => HttpResponse.json({ detail: 'x' }, { status: 400 }), {
      once: true,
    }),
  )
  await userEvent.click(await screen.findByRole('button', { name: 'Try again' }))

  expect(await row(/^Refund/)).toBeInTheDocument()
})
