import { http, HttpResponse } from 'msw'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'

import { server } from '@/test/server'

import { api, setSessionExpiredHandler } from './client'
import { getToken, setToken } from './token'

const onExpired = vi.fn()
let removeHandler: () => void

beforeEach(() => {
  onExpired.mockReset()
  removeHandler = setSessionExpiredHandler(onExpired)
})
afterEach(() => {
  removeHandler()
  setToken(null)
})

function answer(status: number, body: object | string) {
  server.use(
    http.all('/api/x', () =>
      typeof body === 'string'
        ? new HttpResponse(body, { status })
        : HttpResponse.json(body, { status }),
    ),
  )
}

test('sends the token and JSON', async () => {
  let seen: unknown
  server.use(
    http.post('/api/x', async ({ request }) => {
      seen = [request.headers.get('Authorization'), await request.json()]
      return HttpResponse.json({ ok: true })
    }),
  )
  setToken('abc')

  await expect(api('/api/x', { method: 'POST', body: { a: 1 } })).resolves.toEqual({ ok: true })
  expect(seen).toEqual(['Bearer abc', { a: 1 }])
})

test('sends a file as it is, so the browser adds the right header', async () => {
  const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue(Response.json({}))
  const body = new FormData()

  await api('/api/x', { method: 'POST', body })

  const init = fetchMock.mock.calls[0]![1]!
  expect(init.body).toBe(body)
  expect(new Headers(init.headers).has('Content-Type')).toBe(false)
  fetchMock.mockRestore()
})

test.each([
  ['our own errors', 404, { detail: 'Note not found.' }, 'Note not found.'],
  [
    'invalid input',
    422,
    { detail: [{ loc: ['body', 'title'], msg: 'Value error, Title cannot be empty.' }] },
    'Title cannot be empty.',
  ],
  ['an answer that is not JSON', 500, '<html>', 'Something went wrong. Please try again.'],
  [
    'a server in front of a stopped API',
    502,
    '',
    "Can't reach the server. Check your connection and try again.",
  ],
])('reads the message of %s', async (_, status, body, message) => {
  answer(status, body)

  await expect(api('/api/x')).rejects.toMatchObject({ status, message })
})

test('says so when the server cannot be reached', async () => {
  server.use(http.get('/api/x', () => HttpResponse.error()))

  await expect(api('/api/x')).rejects.toMatchObject({
    status: 0,
    message: expect.stringContaining("Can't reach the server"),
  })
})

test('a stopped request is not a connection problem', async () => {
  answer(200, {})
  const controller = new AbortController()
  controller.abort()

  await expect(api('/api/x', { signal: controller.signal })).rejects.toMatchObject({
    name: 'AbortError',
  })
})

test('401 ends the session, but not for a wrong password', async () => {
  answer(401, { detail: 'no' })

  await expect(api('/api/x')).rejects.toMatchObject({ status: 401 })
  expect(onExpired).not.toHaveBeenCalled()

  setToken('old')
  await expect(api('/api/x')).rejects.toMatchObject({ status: 401 })
  expect(onExpired).toHaveBeenCalledOnce()
})

test('a late 401 of an old session does not end the new one', async () => {
  server.use(
    http.get('/api/x', () => {
      setToken('new') // someone signed in while the request was on its way
      return HttpResponse.json({ detail: 'no' }, { status: 401 })
    }),
  )
  setToken('old')

  await expect(api('/api/x')).rejects.toMatchObject({ status: 401 })

  expect(onExpired).not.toHaveBeenCalled()
  expect(getToken()).toBe('new')
})
