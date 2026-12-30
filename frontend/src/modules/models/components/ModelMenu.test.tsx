import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { delay, http, HttpResponse } from 'msw'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'

import { setToken } from '@/shared/api/token'
import { MODELS, renderSignedIn } from '@/test/renderApp'
import { server } from '@/test/server'

let saved: string[]
let questions: { message?: string; retry?: boolean; model?: string }[]

beforeEach(() => {
  saved = []
  questions = []
})
afterEach(() => {
  setToken(null)
  vi.restoreAllMocks()
})

function open() {
  renderSignedIn('/chat')
  server.use(
    http.patch<never, { model: string }>('/api/models/preferences', async ({ request }) => {
      const { model } = await request.json()
      saved.push(model)
      return HttpResponse.json({ models: MODELS, selected: model })
    }),
    http.post<never, (typeof questions)[number]>('/api/chat', async ({ request }) => {
      questions.push(await request.json())
      const events =
        'event: conversation\ndata: {"id": 7, "title": "Hi"}\n\n' +
        'event: error\ndata: {"message": "The AI service is overloaded."}\n\n'
      return new HttpResponse(events, { headers: { 'Content-Type': 'text/event-stream' } })
    }),
  )
}

async function trigger(name: string) {
  await screen.findByRole('button', { name: `Model: ${name}` })
  await act(async () => {}) // Radix draws the button once more when it knows its anchor
  return screen.getByRole('button', { name: `Model: ${name}` })
}
const option = (name: RegExp) =>
  within(screen.getByRole('dialog', { name: 'Model' })).getByRole('button', { name })

test('shows the models, and a click chooses one', async () => {
  open()
  await userEvent.click(await trigger('GPT-OSS 120B'))

  expect(option(/GPT-OSS 120B/)).toHaveAttribute('aria-pressed', 'true')
  expect(option(/Gemini 3.5/)).toHaveAttribute('aria-pressed', 'false')
  expect(option(/Gemini 3.5/)).toHaveTextContent('Long chats')

  await userEvent.click(option(/Gemini 3.5/))

  expect(await trigger('Gemini 3.5')).toHaveFocus()
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  await waitFor(() => expect(saved).toEqual(['gemini']))
})

test('works with the keyboard', async () => {
  open()
  ;(await trigger('GPT-OSS 120B')).focus()

  await userEvent.keyboard('{Enter}')
  expect(option(/GPT-OSS 120B/)).toHaveFocus()
  await userEvent.keyboard('{Escape}')
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()

  await userEvent.keyboard('{Enter}{Tab}{Enter}')
  expect(await trigger('Gemini 3.5')).toBeInTheDocument()
})

test('choosing the same model again saves nothing', async () => {
  open()
  await userEvent.click(await trigger('GPT-OSS 120B'))
  await userEvent.click(option(/GPT-OSS 120B/))

  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(saved).toEqual([])
})

test('the next question and a retry use the model that is chosen then', async () => {
  open()
  // Saving never ends: the question must not wait for it
  server.use(http.patch('/api/models/preferences', () => delay('infinite')))
  await userEvent.type(await screen.findByRole('textbox', { name: 'Message' }), 'Hi{Enter}')
  const again = await screen.findByRole('button', { name: 'Try again' })

  await userEvent.click(await trigger('GPT-OSS 120B'))
  await userEvent.click(option(/Gemini 3.5/))
  await trigger('Gemini 3.5')
  await userEvent.click(again)

  await waitFor(() => expect(questions).toHaveLength(2))
  expect(questions[0]).toEqual({ conversation_id: null, message: 'Hi', model: 'gpt-120b' })
  expect(questions[1]).toEqual({ conversation_id: 7, retry: true, model: 'gemini' })
})

test('a choice that can not be saved is taken back', async () => {
  open()
  server.use(
    http.patch('/api/models/preferences', () =>
      HttpResponse.json({ detail: 'This model is not available.' }, { status: 400 }),
    ),
  )
  await userEvent.click(await trigger('GPT-OSS 120B'))
  await userEvent.click(option(/Gemini 3.5/))

  expect(await screen.findByText(/The model wasn’t saved. This model is not/)).toBeInTheDocument()
  expect(await trigger('GPT-OSS 120B')).toBeInTheDocument()
})

test('without the list the chat still works', async () => {
  open()
  server.use(http.get('/api/models', () => HttpResponse.json({}, { status: 500 })))
  await userEvent.type(await screen.findByRole('textbox', { name: 'Message' }), 'Hi{Enter}')

  await waitFor(() => expect(questions).toEqual([{ conversation_id: null, message: 'Hi' }]))
  expect(screen.queryByRole('button', { name: /^Model/ })).not.toBeInTheDocument()
})

test('on a phone it opens from the bottom', async () => {
  const isPhone = { matches: true, addEventListener() {}, removeEventListener() {} }
  vi.spyOn(window, 'matchMedia').mockReturnValue(isPhone as unknown as MediaQueryList)
  open()
  await userEvent.click(await trigger('GPT-OSS 120B'))
  await userEvent.click(option(/Gemini 3.5/))

  expect(await trigger('Gemini 3.5')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Attach PDF' })).toBeInTheDocument()
})
