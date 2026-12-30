import { expect, test } from 'vitest'

import { buildItems, groupByFile } from './chatItems'
import type { Message, Run } from './types'

const saved = (...texts: string[]): Message[] =>
  texts.map((content, i) => ({
    id: i,
    role: i % 2 ? 'assistant' : 'user',
    content,
    metadata_json: '{}',
    created_at: '',
  }))
const question = (id: number, content: string): Message => ({
  id,
  role: 'user',
  content,
  metadata_json: '{}',
  created_at: '',
})
const run = (changes: Partial<Run>): Run => ({
  id: 1,
  chatId: 5,
  newChat: null,
  question: 'Q',
  position: 0,
  sent: true,
  text: 'partial',
  step: null,
  status: 'running',
  failure: null,
  usedUp: null,
  uncertain: false,
  citations: [],
  tasks: [],
  confirmations: [],
  decisions: {},
  ...changes,
})
const texts = (messages: Message[], ...runs: Run[]) =>
  buildItems(messages, runs).map((item) => item.text)

test('a question that is not loaded yet is added at the end', () => {
  expect(texts(saved('A', 'B'), run({ position: 2 }))).toEqual(['A', 'B', 'Q', 'partial'])
})

test('a saved question is not shown twice', () => {
  expect(texts([...saved('A', 'B'), question(9, 'Q')], run({ position: 2 }))).toEqual([
    'A',
    'B',
    'Q',
    'partial',
  ])
})

test('the saved answer replaces the answer of this visit', () => {
  expect(texts(saved('Q', 'complete'), run({ status: 'done' }))).toEqual(['Q', 'complete'])
})

test('a stopped answer stays between its question and the next one', () => {
  const messages = [question(1, 'Q'), question(2, 'Next')]
  const next = run({ id: 2, question: 'Next', position: 1, text: 'more' })

  expect(texts(messages, run({ status: 'stopped' }), next)).toEqual(['Q', 'partial', 'Next', 'more'])
})

test('the same question again belongs to the second one', () => {
  const messages = [question(1, 'Q'), question(2, 'Q')]
  const again = run({ id: 2, position: 1, text: 'second' })

  expect(texts(messages, run({ status: 'stopped' }), again)).toEqual(['Q', 'partial', 'Q', 'second'])
})

test('knows how many messages the server has', () => {
  const count = (...runs: Run[]) => buildItems([], runs).filter((item) => item.saved).length

  expect(count(run({ status: 'done' }))).toBe(2)
  expect(count(run({ status: 'stopped' }))).toBe(1)
  expect(count(run({ status: 'failed', sent: false }))).toBe(0)
})

test('broken extra data does not break the chat', () => {
  const [message] = saved('A')
  if (!message) throw new Error()

  expect(
    buildItems([{ ...message, role: 'assistant', metadata_json: '{oops' }], [])[0]?.citations,
  ).toEqual([])
})

test('sources are grouped by file with sorted pages', () => {
  const page = (filename: string, number: number) => ({ filename, page: number })

  expect(
    groupByFile([page('a.pdf', 10), page('b.pdf', 1), page('a.pdf', 2), page('a.pdf', 10)]),
  ).toEqual([
    { filename: 'a.pdf', pages: 'p. 2, 10' },
    { filename: 'b.pdf', pages: 'p. 1' },
  ])
})
