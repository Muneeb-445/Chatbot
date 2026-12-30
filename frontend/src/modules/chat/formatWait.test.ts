import { expect, test } from 'vitest'

import { formatWait } from './formatWait'

test.each([
  [1_000, 'about a minute'],
  [18.2 * 60_000, 'about 19 min'],
  [60 * 60_000, 'about 1 h'],
  [340 * 60_000, 'about 5 h 40 min'],
])('%d ms', (milliseconds, text) => {
  expect(formatWait(milliseconds)).toBe(text)
})
