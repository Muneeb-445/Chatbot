import { request } from '@/shared/api/client'
import { unreachable } from '@/shared/api/errors'

import type { ChatEvent } from '../types'

type ChatRequest = (
  /** A question, for a new chat without an ID. */
  | { conversation_id: number | null; message: string }
  /** Answer the last question again, which is already saved. */
  | { conversation_id: number | null; retry: true }
) & {
  /** Without it, the server uses the model that the user has saved. */
  model: string | undefined
}

/** Ask for an answer and return its events. */
export async function* streamChat(
  body: ChatRequest,
  signal: AbortSignal,
): AsyncGenerator<ChatEvent> {
  const response = await request('/api/chat', { method: 'POST', body, signal })
  if (response.body) yield* readEvents(response.body)
}

/**
 * Read Server-Sent Events. The network cuts the text anywhere, also in the middle of an event
 * or of a letter, so what is incomplete waits for the next part.
 */
export async function* readEvents(body: ReadableStream<Uint8Array>): AsyncGenerator<ChatEvent> {
  const reader = body.getReader()
  const decoder = new TextDecoder()
  let waiting = ''
  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) return
      const events = (waiting + decoder.decode(value, { stream: true })).split('\n\n')
      waiting = events.pop() ?? ''
      for (const text of events) {
        const event = parseEvent(text)
        if (event) yield event
      }
    }
  } catch (error) {
    // The browser reports a broken connection as a TypeError
    throw error instanceof TypeError ? unreachable() : error
  } finally {
    reader.cancel().catch(() => {}) // it may be closed already
  }
}

function parseEvent(text: string): ChatEvent | null {
  const lines = text.split('\n')
  const read = (field: string) => lines.find((l) => l.startsWith(field))?.slice(field.length)
  const event = read('event: ')
  const data = read('data: ')
  return event && data ? ({ event, data: JSON.parse(data) } as ChatEvent) : null
}
