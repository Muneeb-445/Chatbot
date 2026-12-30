import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'

import { setToken } from '@/shared/api/token'
import { MODELS, renderSignedIn } from '@/test/renderApp'
import { server } from '@/test/server'

import type { CreatedTask, Message } from '../types'

// jsdom cannot send files, so only the name is sent
vi.mock('@/modules/documents/api/documentsApi', async (importOriginal) => ({
  ...(await importOriginal<object>()),
  uploadDocument: async ({ name }: File) => {
    const response = await fetch('/api/documents', { method: 'POST', body: name })
    return response.json()
  },
}))

type Chat = { id: number; title: string; messages: Message[] }
type Answer = {
  body: { conversation_id: number | null; message?: string; retry?: boolean; model?: string }
  chat: Chat
  send: (event: string, data: object) => void
  /** Save the answer and finish. */
  finish: (text: string, extras?: object) => void
  close: () => void
  signal: AbortSignal
}

/** A small copy of the API. Each question waits in "answers" until the test answers it. */
let chats: Chat[]
let answers: Answer[]
let lastId: number
let tasks: CreatedTask[]
let documents: { id: number; filename: string; status: string; error_message: string }[]
let deletedNotes: number[]

const message = (role: string, content: string, metadata = {}): Message => ({
  id: ++lastId,
  role,
  content,
  metadata_json: JSON.stringify(metadata),
  created_at: '2026-12-01T10:00:00Z',
})

beforeEach(() => {
  lastId = 100
  answers = []
  tasks = []
  documents = []
  deletedNotes = []
  chats = [
    {
      id: 5,
      title: 'Return and refund policy',
      messages: [
        message('user', 'Compare the refund template'),
        message('assistant', 'Both files **cover** returns.', {
          citations: [
            { filename: 'Manual.pdf', page: 4 },
            { filename: 'Manual.pdf', page: 2 },
            { filename: 'template.pdf', page: 2 },
          ],
        }),
      ],
    },
    { id: 3, title: 'Python roadmap', messages: [message('user', 'Hello Python')] },
  ]
})
afterEach(() => {
  setToken(null)
  vi.restoreAllMocks()
})

const times = { created_at: '2026-12-01T10:00:00Z', updated_at: '2026-12-01T10:00:00Z' }
const notFound = () => HttpResponse.json({ detail: 'Conversation not found.' }, { status: 404 })

function open(path: string) {
  const router = renderSignedIn(path)
  const find = (id: unknown) => chats.find((chat) => chat.id === Number(id))
  server.use(
    http.get('/api/conversations', () =>
      HttpResponse.json(chats.map(({ id, title }) => ({ id, title, ...times }))),
    ),
    http.get('/api/conversations/:id', ({ params }) => {
      const chat = find(params.id)
      return chat ? HttpResponse.json({ ...chat, summary: '', ...times }) : notFound()
    }),
    http.patch<{ id: string }, { title: string }>(
      '/api/conversations/:id',
      async ({ params, request }) => {
        const chat = find(params.id)
        if (!chat) return notFound()
        chat.title = (await request.json()).title
        return HttpResponse.json({ id: chat.id, title: chat.title, ...times })
      },
    ),
    http.delete('/api/conversations/:id', ({ params }) => {
      chats = chats.filter((chat) => chat.id !== Number(params.id))
      return HttpResponse.json({ message: 'Conversation deleted.' })
    }),
    http.get('/api/tasks', () => HttpResponse.json(tasks)),
    http.post<never, { task_ids: number[] }>('/api/tasks/bulk-delete', async ({ request }) => {
      const { task_ids } = await request.json()
      const before = tasks.length
      tasks = tasks.filter(({ id }) => !task_ids.includes(id))
      return HttpResponse.json({ deleted_count: before - tasks.length })
    }),
    http.post<never, { note_ids: number[] }>('/api/notes/bulk-delete', async ({ request }) => {
      deletedNotes = (await request.json()).note_ids
      return HttpResponse.json({ deleted_count: deletedNotes.length })
    }),
    http.get('/api/documents', () => HttpResponse.json(documents)),
    http.post('/api/documents', async ({ request }) => {
      const filename = await request.text()
      const document = { id: ++lastId, filename, status: 'processing', error_message: '' }
      documents = [document, ...documents]
      return HttpResponse.json(document, { status: 201 })
    }),
    http.post<never, Answer['body']>('/api/chat', async ({ request }) => {
      const body = await request.json()
      let chat = find(body.conversation_id)
      if (!chat) {
        chat = { id: 10 + chats.length, title: body.message?.slice(0, 48) ?? '', messages: [] }
        chats = [chat, ...chats]
      }
      if (body.message) chat.messages = [...chat.messages, message('user', body.message)]
      let controller: ReadableStreamDefaultController<Uint8Array>
      const stream = new ReadableStream<Uint8Array>({
        start(c) {
          controller = c
        },
      })
      const send: Answer['send'] = (event, data) =>
        controller.enqueue(
          new TextEncoder().encode(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`),
        )
      const opened = chat
      send('conversation', { id: chat.id, title: chat.title })
      answers.push({
        body,
        chat,
        send,
        close: () => controller.close(),
        finish: (text, extras = {}) => {
          const all = { tasks: [], citations: [], confirmations: [], ...extras }
          opened.messages = [...opened.messages, message('assistant', text, all)]
          send('done', all)
          controller.close()
        },
        signal: request.signal,
      })
      return new HttpResponse(stream, { headers: { 'Content-Type': 'text/event-stream' } })
    }),
  )
  return router
}

const heading = (name: string) => screen.findByRole('heading', { level: 1, name })
const box = () => screen.findByRole('textbox', { name: 'Message' })
const button = (name: string) => screen.findByRole('button', { name })
const sidebar = () => within(screen.getByRole('complementary'))
const messages = () => screen.queryAllByRole('article').map((m) => m.textContent)

/** Send a question and wait until the server has it. */
async function ask(question: string) {
  const count = answers.length
  await userEvent.type(await box(), `${question}{Enter}`)
  await waitFor(() => expect(answers).toHaveLength(count + 1))
  const answer = answers.at(-1)
  if (!answer) throw new Error()
  return answer
}

test('shows a saved chat with its sources', async () => {
  open('/chat/5')

  expect(await heading('Return and refund policy')).toBeInTheDocument()
  expect(await screen.findByText('Compare the refund template')).toBeInTheDocument()
  expect(screen.getByText('cover').tagName).toBe('STRONG')
  const sources = within(screen.getByRole('list', { name: 'Sources' })).getAllByRole('listitem')
  expect(sources.map((s) => s.textContent)).toEqual(['Manual.pdf p. 2, 4', 'template.pdf p. 2'])
})

test('a new chat: steps, text, address, title and list', async () => {
  const router = open('/chat')
  expect(await screen.findByText('What can I take off your plate?')).toBeInTheDocument()

  const answer = await ask('Plan my trip')

  await waitFor(() => expect(router.state.location.pathname).toBe('/chat/12'))
  expect(answer.body).toEqual({ conversation_id: null, message: 'Plan my trip', model: 'gpt-120b' })
  expect(await heading('Plan my trip')).toBeInTheDocument()
  expect(await sidebar().findByRole('link', { name: 'Plan my trip' })).toBeInTheDocument()
  expect(await box()).toHaveValue('')

  answer.send('step', { label: 'Searching your documents', step: 1 })
  expect(await screen.findByText('Searching your documents')).toBeInTheDocument()

  answer.send('token', { text: 'First ' })
  answer.send('token', { text: '**pack**' })
  expect(await screen.findByText('pack')).toBeInTheDocument()
  expect(screen.queryByText('Searching your documents')).not.toBeInTheDocument()
  expect(messages()).toEqual(['Plan my trip', 'First pack'])

  answer.finish('First **pack**', { citations: [{ filename: 'Trip.pdf', page: 3 }] })
  expect(await screen.findByRole('list', { name: 'Sources' })).toHaveTextContent('Trip.pdf p. 3')
  expect(await button('Send')).toBeInTheDocument()
  expect(messages()).toHaveLength(2)
})

test('the last line of a cut-off answer is replaced', async () => {
  open('/chat')
  const answer = await ask('Explain')
  answer.send('token', { text: 'Intro\n\nDefin' })
  expect(await screen.findByText('Defin')).toBeInTheDocument()

  answer.send('step', { label: 'Completing the answer', step: 1 })
  expect(await screen.findByText('Completing the answer')).toBeInTheDocument()
  answer.send('text_replaced', { text: 'Intro\n\n' })
  answer.send('token', { text: 'Defining routes' })

  expect(await screen.findByText('Defining routes')).toBeInTheDocument()
  expect(screen.queryByText('Defin')).not.toBeInTheDocument()
})

test('an answer goes on while another page is open', async () => {
  open('/chat')
  const answer = await ask('Long question')
  answer.send('token', { text: 'One' })
  expect(await screen.findByText('One')).toBeInTheDocument()

  await userEvent.click(sidebar().getByRole('link', { name: 'Tasks' }))
  expect(await heading('Tasks')).toBeInTheDocument()
  answer.send('token', { text: ' two' })
  expect(answer.signal.aborted).toBe(false)

  await userEvent.click(sidebar().getByRole('link', { name: 'Chat' }))
  expect(await screen.findByText('One two')).toBeInTheDocument()
  answer.finish('One two three')
  expect(await screen.findByText('One two three')).toBeInTheDocument()
  expect(messages()).toHaveLength(2)
})

test('two chats can answer at the same time', async () => {
  open('/chat/5')
  await screen.findByText('Compare the refund template')
  const first = await ask('First?')

  await userEvent.click(sidebar().getByRole('link', { name: 'Python roadmap' }))
  await screen.findByText('Hello Python')
  const second = await ask('Second?')
  expect(second.body.conversation_id).toBe(3)
  first.send('token', { text: 'for five' })
  second.send('token', { text: 'for three' })

  expect(await screen.findByText('for three')).toBeInTheDocument()
  expect(screen.queryByText('for five')).not.toBeInTheDocument()
  await userEvent.click(sidebar().getByRole('link', { name: 'Return and refund policy' }))
  expect(await screen.findByText('for five')).toBeInTheDocument()
})

test('stopping keeps the text, also after the next question', async () => {
  open('/chat/5')
  await screen.findByText('Compare the refund template')
  const answer = await ask('Tell me a lot')
  answer.send('token', { text: 'Once upon' })
  await screen.findByText('Once upon')

  await userEvent.click(await button('Stop'))

  expect(await screen.findByText('Stopped')).toBeInTheDocument()
  await waitFor(() => expect(answer.signal.aborted).toBe(true))
  const next = await ask('Shorter')
  next.finish('Fine.')
  await screen.findByText('Fine.')
  expect(messages().slice(2)).toEqual(['Tell me a lot', 'Once uponStopped', 'Shorter', 'Fine.'])
})

const retry = async () =>
  userEvent.click(await within(screen.getByRole('main')).findByRole('button', { name: 'Try again' }))
const nextAnswer = async (count: number) => {
  await waitFor(() => expect(answers).toHaveLength(count))
  return answers.at(-1) as Answer
}

test('an error of the server: the retry does not send the question again', async () => {
  open('/chat')
  const answer = await ask('Hello')

  answer.send('error', { message: "The AI service's daily limit is reached." })

  const banner = await screen.findByRole('alert')
  expect(banner).toHaveTextContent('No reply came back')
  expect(banner).toHaveTextContent(
    "Your message is saved and no tasks were created. The AI service's daily limit is reached.",
  )
  await retry()
  const second = await nextAnswer(2)
  expect(second.body).toEqual({ conversation_id: 12, retry: true, model: 'gpt-120b' })
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  second.finish('Hi!')
  expect(await screen.findByText('Hi!')).toBeInTheDocument()
  expect(messages()).toEqual(['Hello', 'Hi!'])
})

test('a lost connection: asks again only without a saved answer', async () => {
  open('/chat')
  const answer = await ask('Hello')
  answer.send('token', { text: 'Half an' })
  answer.close()

  const banner = await screen.findByRole('alert')
  expect(banner).toHaveTextContent('The reply is not complete')
  expect(banner).toHaveTextContent('Some changes may already be saved.')
  expect(screen.getByText('Half an')).toBeInTheDocument()
  await retry()
  const second = await nextAnswer(2)
  expect(second.body).toEqual({ conversation_id: 12, retry: true, model: 'gpt-120b' })

  // It fails again, but this time the server has finished the answer
  second.send('error', { message: 'Busy.' })
  expect(await screen.findByRole('alert')).toHaveTextContent('Your message is saved. Busy.')
  await retry()
  const third = await nextAnswer(3)
  third.close()
  await screen.findByText('The connection was lost. Some changes may already be saved.')
  third.chat.messages = [...third.chat.messages, message('assistant', 'Complete')]
  await retry()

  expect(await screen.findByText('Complete')).toBeInTheDocument()
  expect(answers).toHaveLength(3)
  expect(messages()).toEqual(['Hello', 'Complete'])
})

test('a refused question is sent again, and stays a new chat until then', async () => {
  const router = open('/chat')
  server.use(
    http.post(
      '/api/chat',
      () => HttpResponse.json({ detail: 'You are sending messages too quickly.' }, { status: 429 }),
      { once: true },
    ),
  )
  await userEvent.type(await box(), 'Hello{Enter}')
  const banner = await screen.findByRole('alert')
  expect(banner).toHaveTextContent('Your message was not sent')
  expect(banner).toHaveTextContent('too quickly')
  expect(router.state.location.pathname).toBe('/chat')

  await retry()

  const answer = await nextAnswer(1)
  expect(answer.body).toEqual({ conversation_id: null, message: 'Hello', model: 'gpt-120b' })
  await waitFor(() => expect(router.state.location.pathname).toBe('/chat/12'))
  expect(messages()).toHaveLength(2)
})

test('only the last question can be tried again', async () => {
  open('/chat')
  const answer = await ask('First')
  answer.send('error', { message: 'Busy.' })
  await screen.findByRole('alert')
  const second = await ask('Second')

  expect(screen.getByRole('alert')).toHaveTextContent('Busy.')
  expect(screen.queryByRole('button', { name: 'Try again' })).not.toBeInTheDocument()
  second.finish('Fine.')
  await screen.findByText('Fine.')
  expect(messages()).toHaveLength(3)
})

const newTask = (id: number, title: string): CreatedTask => ({
  id,
  title,
  description: `About ${title}`,
  due_date: id === 53 ? '2030-01-05' : null,
  status: 'open',
  source: 'chat',
})

test('created tasks: undo one, undo all, view', async () => {
  const router = open('/chat')
  const answer = await ask('Create 3 tasks')
  const created = [newTask(53, 'Setup'), newTask(54, 'Install'), newTask(55, 'Test')]
  for (const task of created) {
    tasks = [task, ...tasks]
    answer.send('task_created', { task })
  }
  expect(await screen.findByText('3 tasks created')).toBeInTheDocument()
  answer.finish('Done.', { tasks: created })
  await waitFor(async () => expect(await button('Undo: Setup')).toBeEnabled())
  expect(screen.getByText('Due 5 Jan 2030')).toBeInTheDocument()
  expect(screen.queryByText('Undone')).not.toBeInTheDocument()

  await userEvent.click(await button('Undo: Setup'))
  expect(await screen.findByText('Undone')).toBeInTheDocument()
  expect(tasks.map(({ id }) => id)).toEqual([55, 54])

  await userEvent.click(await button('Undo all'))
  await waitFor(() => expect(screen.getAllByText('Undone')).toHaveLength(3))
  expect(tasks).toEqual([])
  expect(screen.queryByRole('button', { name: 'Undo all' })).not.toBeInTheDocument()

  await userEvent.click(await button('View tasks'))
  expect(router.state.location.pathname).toBe('/tasks')
})

test('an old chat knows which tasks are gone', async () => {
  const created = [newTask(53, 'Setup'), newTask(54, 'Install')]
  tasks = [newTask(54, 'Install')]
  chats = [
    {
      id: 5,
      title: 'Old',
      messages: [message('user', 'Create'), message('assistant', 'Done.', { tasks: created })],
    },
  ]
  open('/chat/5')

  expect(await screen.findByText('Undone')).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Undo: Setup' })).not.toBeInTheDocument()
  expect(await button('Undo: Install')).toBeEnabled()
})

const deleteNotes = {
  action: 'delete_notes',
  target_ids: [1, 2, 3],
  titles: ['Shopping', 'Ideas'],
}

test('deletes notes only after the user agrees', async () => {
  open('/chat')
  const answer = await ask('Delete all my notes')
  answer.send('confirmation', deleteNotes)
  answer.finish('Please confirm.', { confirmations: [deleteNotes] })
  await screen.findByText('Please confirm.')

  const card = within(await screen.findByRole('group', { name: 'Delete 3 notes?' }))
  expect(card.getAllByRole('listitem').map((li) => li.textContent)).toEqual([
    'Shopping',
    'Ideas',
    'and 1 more',
  ])
  expect(deletedNotes).toEqual([])
  await userEvent.click(card.getByRole('button', { name: 'Delete' }))

  expect(await screen.findByText('3 notes deleted')).toBeInTheDocument()
  expect(deletedNotes).toEqual([1, 2, 3])
  expect(screen.queryByRole('button', { name: 'Delete' })).not.toBeInTheDocument()
})

test('cancels, and a failed deletion can be repeated', async () => {
  tasks = [newTask(53, 'Setup')]
  open('/chat')
  const answer = await ask('Delete')
  const one = { action: 'delete_task', target_id: 53, title: 'Setup' }
  answer.send('confirmation', one)
  answer.send('confirmation', deleteNotes)
  answer.finish('Please confirm.', { confirmations: [one, deleteNotes] })
  await screen.findByText('Please confirm.')

  const notes = within(await screen.findByRole('group', { name: 'Delete 3 notes?' }))
  await userEvent.click(notes.getByRole('button', { name: 'Cancel' }))
  expect(await screen.findByText('Cancelled. Nothing was deleted.')).toBeInTheDocument()
  expect(deletedNotes).toEqual([])

  server.use(
    http.post(
      '/api/tasks/bulk-delete',
      () => HttpResponse.json({ detail: 'It did not work.' }, { status: 500 }),
      { once: true },
    ),
  )
  const task = within(screen.getByRole('group', { name: 'Delete 1 task?' }))
  await userEvent.click(task.getByRole('button', { name: 'Delete' }))
  expect(await screen.findByText('It did not work.')).toBeInTheDocument()
  await userEvent.click(task.getByRole('button', { name: 'Delete' }))
  expect(await screen.findByText('1 task deleted')).toBeInTheDocument()
  expect(tasks).toEqual([])
})

test('a request to delete of an earlier visit is closed', async () => {
  chats = [
    {
      id: 5,
      title: 'Old',
      messages: [
        message('user', 'Delete'),
        message('assistant', 'Please confirm.', { confirmations: [deleteNotes] }),
      ],
    },
  ]
  open('/chat/5')

  expect(await screen.findByText('Request to delete 3 notes: closed')).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Delete' })).not.toBeInTheDocument()
})

test('attached PDFs: wait until they are read, then their names are part of the question', async () => {
  open('/chat')
  const input = await box()
  const files = await screen.findByLabelText('PDF files')
  const chosen = [new File(['x'], 'Policy.pdf'), new File(['x'], 'letter.docx')]
  await userEvent.setup({ applyAccept: false }).upload(files, chosen)

  const list = within(await screen.findByRole('list', { name: 'Attached PDFs' }))
  expect(await list.findByText('Reading')).toBeInTheDocument()
  expect(await list.findByText('Only PDF files can be added.')).toBeInTheDocument()
  await userEvent.type(input, 'Summarise this')
  expect(await button('Send')).toBeDisabled()

  documents = documents.map((document) => ({ ...document, status: 'ready' }))
  expect(await list.findByText('Ready')).toBeInTheDocument()
  const answer = await ask('')

  expect(answer.body.message).toBe('Summarise this\n\nAttached PDF: "Policy.pdf"')
  expect(screen.queryByRole('list', { name: 'Attached PDFs' })).not.toBeInTheDocument()
})

test('a PDF that can not be read says why and can be removed', async () => {
  open('/chat')
  await userEvent.upload(await screen.findByLabelText('PDF files'), new File(['x'], 'Scan.pdf'))
  await screen.findByText('Reading')

  documents = documents.map((document) => ({
    ...document,
    status: 'failed',
    error_message: 'No readable text found',
  }))
  expect(await screen.findByText('No readable text found')).toBeInTheDocument()
  await userEvent.click(await button('Remove Scan.pdf'))

  expect(screen.queryByText('Scan.pdf')).not.toBeInTheDocument()
})

test('"+" starts an empty chat, and "Chat" returns to the last one', async () => {
  const router = open('/chat/5')
  await screen.findByText('Compare the refund template')
  await userEvent.click(sidebar().getByRole('link', { name: 'Tasks' }))
  await heading('Tasks')
  await userEvent.click(sidebar().getByRole('link', { name: 'Chat' }))
  expect(router.state.location.pathname).toBe('/chat/5')

  await userEvent.click(sidebar().getByRole('link', { name: 'New chat' }))
  await screen.findByText('What can I take off your plate?')
  await ask('Another')
  await waitFor(() => expect(router.state.location.pathname).toBe('/chat/12'))

  await userEvent.click(sidebar().getByRole('link', { name: 'New chat' }))
  expect(await screen.findByText('What can I take off your plate?')).toBeInTheDocument()
  expect(messages()).toEqual([])
})

test('unsent text waits in its chat', async () => {
  open('/chat/5')
  await screen.findByText('Compare the refund template')
  await userEvent.type(await box(), 'Half a sen')

  await userEvent.click(sidebar().getByRole('link', { name: 'Python roadmap' }))
  await screen.findByText('Hello Python')
  expect(await box()).toHaveValue('')

  await userEvent.click(sidebar().getByRole('link', { name: 'Return and refund policy' }))
  await screen.findByText('Compare the refund template')
  expect(await box()).toHaveValue('Half a sen')
})

test('a card starts the message but does not send it', async () => {
  open('/chat')

  await userEvent.click(await screen.findByRole('button', { name: /^Plan my week/ }))

  await waitFor(async () => expect(await box()).toHaveFocus())
  expect(await box()).toHaveValue('Create tasks for my week: ')
  expect(answers).toEqual([])
})

test('a question from another page is prepared in a new chat', async () => {
  const router = open('/chat/5')
  await screen.findByText('Compare the refund template')
  await ask('Running')

  await act(() => router.navigate('/chat', { state: { question: 'What is in "a.pdf"?' } }))

  await waitFor(async () => expect(await box()).toHaveValue('What is in "a.pdf"?'))
  expect(router.state.location).toMatchObject({ pathname: '/chat', state: null })
  expect(messages()).toEqual([])
  expect(answers).toHaveLength(1)
})

test('keys and limits of the message box', async () => {
  open('/chat')
  const input = await box()
  expect(await button('Send')).toBeDisabled()

  await userEvent.type(input, '  {Enter}a{Shift>}{Enter}{/Shift}b')
  expect(input).toHaveValue('  a\nb')
  fireEvent.keyDown(input, { key: 'Enter', isComposing: true })
  expect(answers).toEqual([])

  fireEvent.change(input, { target: { value: '👋'.repeat(8000) } })
  expect(await button('Send')).toBeEnabled()
  fireEvent.change(input, { target: { value: 'a'.repeat(8001) } })
  expect(screen.getByRole('alert')).toHaveTextContent('Too long: 8,001 of 8,000 characters')
  expect(await button('Send')).toBeDisabled()
})

test('renames a chat', async () => {
  open('/chat/5')
  await userEvent.click(await button('Options for Return and refund policy'))
  await userEvent.click(await screen.findByRole('menuitem', { name: 'Rename' }))

  const name = await screen.findByRole('textbox', { name: 'Name' })
  await userEvent.clear(name)
  await userEvent.type(name, ' Refunds {Enter}')

  expect(await heading('Refunds')).toBeInTheDocument()
  expect(sidebar().getByRole('link', { name: 'Refunds' })).toBeInTheDocument()
  expect(chats[0]?.title).toBe('Refunds')
})

test('deletes a chat and stops its answer', async () => {
  const router = open('/chat/5')
  await screen.findByText('Compare the refund template')
  const answer = await ask('Running')

  await userEvent.click(await button('Options for Return and refund policy'))
  await userEvent.click(await screen.findByRole('menuitem', { name: 'Delete' }))
  await userEvent.click(await button('Delete chat'))

  expect(await screen.findByText('What can I take off your plate?')).toBeInTheDocument()
  expect(router.state.location.pathname).toBe('/chat')
  await waitFor(() => expect(answer.signal.aborted).toBe(true))
  expect(sidebar().queryByRole('link', { name: /Return/ })).not.toBeInTheDocument()
  expect(sidebar().getByRole('link', { name: 'Chat' })).toHaveAttribute('href', '/chat')
})

test.each(['/chat/99', '/chat/abc'])('%s is gone', async (path) => {
  open(path)

  expect(await screen.findByText('This chat is gone')).toBeInTheDocument()
  expect(await heading('Chat not found')).toBeInTheDocument()
})

test('offers another try when a chat can not be loaded', async () => {
  open('/chat/5')
  server.use(
    http.get('/api/conversations/5', () => HttpResponse.json({ detail: 'x' }, { status: 400 }), {
      once: true,
    }),
  )

  const banner = await screen.findByRole('alert')
  await userEvent.click(within(banner).getByRole('button', { name: 'Try again' }))

  expect(await screen.findByText('Compare the refund template')).toBeInTheDocument()
})

test('on a phone the clock opens the list, and Enter makes a new line', async () => {
  const isPhone = { matches: true, addEventListener() {}, removeEventListener() {} }
  vi.spyOn(window, 'matchMedia').mockReturnValue(isPhone as unknown as MediaQueryList)
  const router = open('/chat/5')
  await screen.findByText('Compare the refund template')

  await userEvent.type(await box(), 'a{Enter}b')
  expect(await box()).toHaveValue('a\nb')

  await userEvent.click(await button('Recent chats'))
  const dialog = within(await screen.findByRole('dialog'))
  await userEvent.click(await dialog.findByRole('link', { name: 'Python roadmap' }))
  expect(await screen.findByText('Hello Python')).toBeInTheDocument()
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()

  await userEvent.click(await button('Recent chats'))
  await userEvent.click(
    within(await screen.findByRole('dialog')).getByRole('button', { name: 'New chat' }),
  )
  expect(await screen.findByText('What can I take off your plate?')).toBeInTheDocument()
  expect(router.state.location.pathname).toBe('/chat')
})

test('signing out stops answers', async () => {
  open('/chat')
  const answer = await ask('Private')
  server.use(
    http.get('/api/conversations', () => HttpResponse.json({ detail: 'no' }, { status: 401 })),
  )

  answer.finish('Secret') // loads the list again, which ends the session

  expect(await heading('Welcome back')).toBeInTheDocument()
  expect(screen.queryByText('Secret')).not.toBeInTheDocument()
})

const usedUp = (free_in_seconds: number | null, other: object | null = OTHER) => ({
  model: { id: 'gpt-120b', name: 'GPT-OSS 120B' },
  free_in_seconds,
  other,
})
const OTHER = { id: 'gemini', name: 'Gemini 3.5' }
const acceptModel = () =>
  server.use(
    http.patch('/api/models/preferences', () =>
      HttpResponse.json({ models: MODELS, selected: 'gemini' }),
    ),
  )

test('a used-up model: one click asks another one the same question', async () => {
  open('/chat')
  acceptModel()
  const answer = await ask('Hello')
  answer.send('model_used_up', usedUp(1140))
  answer.send('error', { message: 'The daily limit is reached.' })

  expect(
    await screen.findByText(
      (_, element) =>
        element?.tagName === 'P' &&
        element.textContent === 'GPT-OSS 120B is used up for now. Try again in about 19 min.',
    ),
  ).toBeInTheDocument()
  expect(await screen.findByRole('alert')).not.toHaveTextContent('daily limit')
  await userEvent.click(await button('Use Gemini 3.5'))

  const second = await nextAnswer(2)
  expect(second.body).toEqual({ conversation_id: 12, retry: true, model: 'gemini' })
  expect(await button('Model: Gemini 3.5')).toBeInTheDocument()
  expect(screen.queryByText(/is used up/)).not.toBeInTheDocument()
  second.finish('Hi!')
  expect(await screen.findByText('Hi!')).toBeInTheDocument()
  expect(messages()).toEqual(['Hello', 'Hi!'])
})

test('a model that is used up after a change: the button only switches', async () => {
  open('/chat')
  acceptModel()
  const answer = await ask('Hello')
  answer.send('model_used_up', usedUp(null))
  answer.finish('Created. The daily limit is reached.')

  expect(await screen.findByText('GPT-OSS 120B is used up for today.')).toBeInTheDocument()
  await userEvent.click(await button('Use Gemini 3.5'))

  expect(await button('Model: Gemini 3.5')).toBeInTheDocument()
  expect(screen.queryByText(/is used up/)).not.toBeInTheDocument()
  expect(answers).toHaveLength(1)
})

test('without another model there is only the message', async () => {
  open('/chat')
  const answer = await ask('Hello')
  answer.send('model_used_up', usedUp(null, null))
  answer.send('error', { message: 'The daily limit is reached.' })

  expect(await screen.findByText('GPT-OSS 120B is used up for today.')).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: /^Use / })).not.toBeInTheDocument()
  expect(await button('Try again')).toBeInTheDocument()
})
