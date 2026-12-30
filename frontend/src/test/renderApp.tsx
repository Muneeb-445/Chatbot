import { render } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { createMemoryRouter, RouterProvider } from 'react-router'

import { Providers } from '@/app/providers'
import { routes } from '@/app/router'
import { setToken } from '@/shared/api/token'

import { server } from './server'

export const USER = { id: 1, email: 'docker@gmail.com', created_at: '2026-12-01T10:00:00Z' }

export const MODELS = [
  { id: 'gpt-120b', name: 'GPT-OSS 120B', description: 'Careful answers', provider_id: 'groq' },
  { id: 'gemini', name: 'Gemini 3.5', description: 'Long chats', provider_id: 'gemini' },
]

/** Open the whole app at an address. */
export function renderApp(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(
    <Providers>
      <RouterProvider router={router} />
    </Providers>,
  )
  return router
}

/** Open the whole app as a signed-in user without chats. */
export function renderSignedIn(path: string) {
  setToken('test-token')
  server.use(
    http.get('/api/auth/me', () => HttpResponse.json(USER)),
    http.get('/api/conversations', () => HttpResponse.json([])),
    http.get('/api/models', () => HttpResponse.json({ models: MODELS, selected: 'gpt-120b' })),
  )
  return renderApp(path)
}
