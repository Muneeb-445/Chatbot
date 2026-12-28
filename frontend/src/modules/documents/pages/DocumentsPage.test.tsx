import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { delay, http, HttpResponse } from 'msw'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'

import { api } from '@/shared/api/client'
import { setToken } from '@/shared/api/token'
import { renderSignedIn } from '@/test/renderApp'
import { server } from '@/test/server'

import type { Document } from '../types'

// jsdom cannot send files, so the fake server gets only the name
vi.mock(import('../api/documentsApi'), async (load) => ({
  ...(await load()),
  uploadDocument: ({ name }) => api('/api/documents', { method: 'POST', body: { name } }),
}))

/** A small copy of the documents API. */
let documents: Document[]
let uploads: string[]
let listed: number
let onUpload: () => Promise<Response | void> | Response | void

function pdf(id: number, filename: string, more: Partial<Document> = {}): Document {
  return {
    id,
    filename,
    file_size: 24_000,
    status: 'ready',
    error_message: '',
    page_count: 8,
    created_at: '2026-12-27T10:00:00Z',
    ...more,
  }
}

beforeEach(() => {
  uploads = []
  listed = 0
  onUpload = () => {}
  documents = [pdf(1, 'Policy.pdf')]
})
afterEach(() => setToken(null))

function open() {
  const router = renderSignedIn('/documents')
  server.use(
    http.get('/api/documents', () => {
      listed++
      return HttpResponse.json(documents)
    }),
    http.post<never, { name: string }>('/api/documents', async ({ request }) => {
      const { name } = await request.json()
      uploads.push(name)
      const refused = await onUpload()
      if (refused) return refused
      const created = pdf(100 + uploads.length, name, { status: 'processing' })
      documents = [created, ...documents]
      return HttpResponse.json(created, { status: 201 })
    }),
    http.post<{ id: string }>('/api/documents/:id/retry', ({ params }) => {
      documents = documents.map((d) =>
        d.id === Number(params.id) ? { ...d, status: 'processing', error_message: '' } : d,
      )
      return HttpResponse.json(documents[0])
    }),
    http.delete<{ id: string }>('/api/documents/:id', ({ params }) => {
      documents = documents.filter((d) => d.id !== Number(params.id))
      return HttpResponse.json({ message: 'Document deleted.' })
    }),
  )
  return router
}

const card = async (name: string) => within(await screen.findByRole('listitem', { name }))
const file = (name: string) => new File(['%PDF-1.4'], name, { type: 'application/pdf' })
const choose = (...files: File[]) =>
  userEvent.upload(screen.getByLabelText('PDF files'), files, { applyAccept: false })

test('a ready PDF opens a new chat with a prepared question', async () => {
  const router = open()
  const policy = await card('Policy.pdf')
  expect(policy.getByText('23 KB, 8 pages')).toBeInTheDocument()
  expect(policy.getByText('Ready')).toBeInTheDocument()

  await userEvent.click(policy.getByRole('button', { name: 'Ask about this' }))

  expect(router.state.location).toMatchObject({
    pathname: '/chat',
    search: '',
    state: { question: 'What are the main points of "Policy.pdf"?' },
  })
})

test('a PDF with unreadable pages says so, and can be used', async () => {
  const message = '1 of 3 pages could not be read (scanned): 3'
  documents = [pdf(1, 'Mixed.pdf', { error_message: message })]
  open()

  const mixed = await card('Mixed.pdf')
  expect(mixed.getByText(message)).toBeInTheDocument()
  expect(mixed.getByRole('button', { name: 'Ask about this' })).toBeInTheDocument()
})

test('asks for the status only while a PDF is being read', async () => {
  documents = [pdf(1, 'Long.pdf', { status: 'processing', page_count: 0 })]
  open()
  const long = await card('Long.pdf')
  expect(long.getByText('Reading')).toBeInTheDocument()
  expect(long.getByText('You can ask once it’s ready')).toBeInTheDocument()
  expect(long.queryByRole('button', { name: 'Ask about this' })).not.toBeInTheDocument()

  documents = [pdf(1, 'Long.pdf')]
  expect(await long.findByText('Ready')).toBeInTheDocument()

  const before = listed
  await act(() => delay(2000))
  expect(listed).toBe(before)
})

test('a failed PDF can be tried again', async () => {
  documents = [pdf(1, 'Scan.pdf', { status: 'failed', error_message: 'No readable text found' })]
  open()
  const scan = await card('Scan.pdf')
  expect(scan.getByText('No readable text found')).toBeInTheDocument()

  await userEvent.click(scan.getByRole('button', { name: 'Try again' }))

  expect(await scan.findByText('Reading')).toBeInTheDocument()
  documents = [pdf(1, 'Scan.pdf')]
  expect(await scan.findByText('Ready')).toBeInTheDocument()
})

test('uploads several PDFs one after another', async () => {
  let running = 0
  let most = 0
  onUpload = async () => {
    most = Math.max(most, ++running)
    await delay(300)
    running--
  }
  open()
  await card('Policy.pdf')

  await choose(file('A.pdf'), file('B.pdf'))

  expect((await card('A.pdf')).getByText('Uploading')).toBeInTheDocument()
  expect((await card('B.pdf')).getByText('Uploading')).toBeInTheDocument()
  await waitFor(() => expect(screen.getAllByText('Reading')).toHaveLength(2))
  expect(screen.queryByText('Uploading')).not.toBeInTheDocument()
  expect(uploads).toEqual(['A.pdf', 'B.pdf'])
  expect(most).toBe(1)
})

test('an upload goes on while another page is open', async () => {
  onUpload = () => delay(300)
  open()
  await card('Policy.pdf')
  await choose(file('A.pdf'))
  await userEvent.click(within(screen.getByRole('complementary')).getByText('Notes'))
  await userEvent.click(within(screen.getByRole('complementary')).getByText('Documents'))

  expect((await card('A.pdf')).getByText('Uploading')).toBeInTheDocument()
  expect(await screen.findByText('Reading')).toBeInTheDocument()
})

test('files that do not fit are not sent, and the others are', async () => {
  open()
  await card('Policy.pdf')

  await choose(file('letter.docx'), file('A.pdf'))

  const alert = await screen.findByRole('alert')
  expect(alert).toHaveTextContent('letter.docx was not addedOnly PDF files can be added.')
  expect(await screen.findByText('Reading')).toBeInTheDocument()
  expect(uploads).toEqual(['A.pdf'])

  // The next upload clears the message
  await choose(file('B.pdf'))
  await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument())
})

test('shows why the server refused a PDF', async () => {
  onUpload = () => HttpResponse.json({ detail: 'This PDF is protected.' }, { status: 400 })
  open()
  await card('Policy.pdf')

  await choose(file('Locked.pdf'))

  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Locked.pdf was not addedThis PDF is protected.',
  )
})

test('dropping a file uploads it, dropping text does nothing', async () => {
  documents = []
  open()
  const area = await screen.findByRole('button', { name: /Skip the reading. Just ask./ })

  const textDrop = fireEvent.drop(area, { dataTransfer: { types: ['text/plain'], files: [] } })
  expect(textDrop).toBe(true) // left to the browser
  const fileDrop = fireEvent.drop(area, {
    dataTransfer: { types: ['Files'], files: [file('A.pdf')] },
  })
  expect(fileDrop).toBe(false) // otherwise the browser would open the PDF

  expect(await screen.findByText('Reading')).toBeInTheDocument()
  expect(uploads).toEqual(['A.pdf'])
})

test('deleting asks first', async () => {
  open()
  const policy = await card('Policy.pdf')
  await userEvent.click(policy.getByRole('button', { name: 'Options for Policy.pdf' }))
  await userEvent.click(screen.getByRole('menuitem', { name: 'Delete' }))
  const dialog = within(await screen.findByRole('dialog'))
  expect(documents).toHaveLength(1)

  await userEvent.click(dialog.getByRole('button', { name: 'Delete PDF' }))

  expect(await screen.findByText('PDF deleted')).toBeInTheDocument()
  expect(await screen.findByText('Skip the reading. Just ask.')).toBeInTheDocument()
})

test('when loading fails, it can be tried again', async () => {
  open()
  server.use(
    http.get('/api/documents', () => HttpResponse.json({ detail: 'x' }, { status: 400 }), {
      once: true,
    }),
  )

  await userEvent.click(await screen.findByRole('button', { name: 'Try again' }))

  expect(await card('Policy.pdf')).toBeTruthy()
})
