import { expect, test } from 'vitest'

import type { ChatEvent } from '../types'
import { readEvents } from './streamChat'

const bytes = (text: string) => new TextEncoder().encode(text)
const token = (text: string) => `event: token\ndata: ${JSON.stringify({ text })}\n\n`

async function read(parts: Uint8Array[], error?: Error) {
  const events: ChatEvent[] = []
  const body = new ReadableStream<Uint8Array>({
    pull(controller) {
      const part = parts.shift()
      if (part) controller.enqueue(part)
      else if (error) controller.error(error)
      else controller.close()
    },
  })
  for await (const event of readEvents(body)) events.push(event)
  return events
}

const texts = (events: ChatEvent[]) =>
  events.map((event) => (event.event === 'token' ? event.data.text : event.event))

test('several events in one part', async () => {
  const text = `event: status\ndata: {"state":"thinking","step":1}\n\n${token('Hi')}${token(' you')}`

  expect(texts(await read([bytes(text)]))).toEqual(['status', 'Hi', ' you'])
})

test('cut at every possible place, also in the middle of a letter', async () => {
  const all = bytes(token('Grüße 👋\n\nنمبر') + token('end'))

  for (let i = 1; i < all.length; i++) {
    const events = await read([all.slice(0, i), all.slice(i)])
    expect(texts(events)).toEqual(['Grüße 👋\n\nنمبر', 'end'])
  }
})

test('an incomplete event at the end is left out', async () => {
  expect(texts(await read([bytes(`${token('Hi')}event: token\ndata: {"te`)]))).toEqual(['Hi'])
})

test('comments and unknown lines do no harm', async () => {
  expect(texts(await read([bytes(`: ping\n\nid: 5\n${token('Hi')}`)]))).toEqual(['Hi'])
})

test('a broken connection has a message for the user', async () => {
  await expect(read([bytes(token('Hi'))], new TypeError('network error'))).rejects.toThrow(
    'Can\'t reach the server',
  )
})
