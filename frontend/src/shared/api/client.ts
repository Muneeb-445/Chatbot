import { errorFromResponse, unreachable } from './errors'
import { getToken } from './token'

type RequestOptions = {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE'
  /** An object is sent as JSON, FormData as a file upload. */
  body?: object
  signal?: AbortSignal
}

let onSessionExpired = () => {}

/** Called when the server no longer accepts the token. Returns a function that removes it. */
export function setSessionExpiredHandler(handler: () => void) {
  onSessionExpired = handler
  return () => {
    if (onSessionExpired === handler) onSessionExpired = () => {}
  }
}

/** Send a request to our API and return the raw response, for answers that are streamed. */
export async function request(path: string, options: RequestOptions = {}): Promise<Response> {
  const { method = 'GET', body, signal } = options
  const token = getToken()
  const headers = new Headers()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (body && !(body instanceof FormData)) headers.set('Content-Type', 'application/json')

  let response: Response
  try {
    response = await fetch(path, {
      method,
      headers,
      signal,
      body: body instanceof FormData ? body : body && JSON.stringify(body),
    })
  } catch (error) {
    if (signal?.aborted) throw error
    throw unreachable()
  }

  if (!response.ok) {
    // Not for a wrong password (no token yet), nor for a late answer to a session that has ended
    if (response.status === 401 && token && token === getToken()) onSessionExpired()
    throw await errorFromResponse(response)
  }
  return response
}

/** Send a request to our API and return the JSON answer. */
export async function api<T>(path: string, options?: RequestOptions): Promise<T> {
  const response = await request(path, options)
  try {
    return (await response.json()) as T
  } catch (error) {
    if (options?.signal?.aborted) throw error
    throw unreachable() // the connection broke in the middle of the answer
  }
}
