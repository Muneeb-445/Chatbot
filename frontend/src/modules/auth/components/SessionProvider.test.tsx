import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, renderHook, waitFor } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { afterEach, expect, test } from 'vitest'

import { api } from '@/shared/api/client'
import { setToken } from '@/shared/api/token'
import { keepForUser, readForUser } from '@/shared/lib/userStorage'
import { USER } from '@/test/renderApp'
import { server } from '@/test/server'

import { useSession } from '../hooks/sessionContext'
import { SessionProvider } from './SessionProvider'

afterEach(() => setToken(null))

async function signedIn() {
  setToken('test-token')
  server.use(http.get('/api/auth/me', () => HttpResponse.json(USER)))
  const queryClient = new QueryClient()
  const { result } = renderHook(useSession, {
    wrapper: ({ children }) => (
      <QueryClientProvider client={queryClient}>
        <SessionProvider>{children}</SessionProvider>
      </QueryClientProvider>
    ),
  })
  await waitFor(() => expect(result.current.status).toBe('signedIn'))
  keepForUser('test', USER.id, 'unsaved')
  return result
}

test('signing out removes what is kept in the browser for the user', async () => {
  const session = await signedIn()

  act(() => session.current.endSession())

  expect(session.current.status).toBe('signedOut')
  expect(readForUser('test', USER.id)).toBeNull()
})

test('an expired session keeps it, but only for the same user', async () => {
  const session = await signedIn()
  server.use(http.get('/api/x', () => HttpResponse.json({ detail: 'no' }, { status: 401 })))

  await act(() => api('/api/x').catch(() => {}))

  expect(session.current.status).toBe('signedOut')
  expect(readForUser('test', USER.id)).toBe('unsaved')
  expect(readForUser('test', USER.id + 1)).toBeNull()
})
