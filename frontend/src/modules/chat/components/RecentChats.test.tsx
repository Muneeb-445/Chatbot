import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { afterEach, expect, test } from 'vitest'

import { setToken } from '@/shared/api/token'
import { renderSignedIn } from '@/test/renderApp'
import { server } from '@/test/server'

afterEach(() => setToken(null))

const CHATS = [
  { id: 5, title: 'Return and refund policy', created_at: '', updated_at: '' },
  { id: 3, title: 'Python roadmap', created_at: '', updated_at: '' },
]

test('lists the chats and marks the open one', async () => {
  renderSignedIn('/chat/3')
  server.use(
    http.get('/api/conversations', () => HttpResponse.json(CHATS)),
    http.get('/api/conversations/3', () => HttpResponse.json({ ...CHATS[1], messages: [] })),
  )

  const recent = within(await screen.findByRole('region', { name: 'Recent' }))
  expect(await recent.findByRole('link', { name: 'Python roadmap' })).toHaveAttribute(
    'aria-current',
    'page',
  )
  expect(recent.getByRole('link', { name: 'Return and refund policy' })).toHaveAttribute(
    'href',
    '/chat/5',
  )
  expect(recent.getByRole('link', { name: 'New chat' })).toHaveAttribute('href', '/chat')
})

test('says when there are no chats', async () => {
  renderSignedIn('/tasks')

  expect(await screen.findByText('No chats yet.')).toBeInTheDocument()
})

test('offers another try when loading fails', async () => {
  let works = false
  renderSignedIn('/tasks')
  server.use(
    http.get('/api/conversations', () =>
      works ? HttpResponse.json(CHATS) : HttpResponse.json({ detail: 'x' }, { status: 400 }),
    ),
  )
  expect(await screen.findByText('Chats can’t be loaded.')).toBeInTheDocument()

  works = true
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }))

  expect(await screen.findByRole('link', { name: 'Python roadmap' })).toBeInTheDocument()
})
