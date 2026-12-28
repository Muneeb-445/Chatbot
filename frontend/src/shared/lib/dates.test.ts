import { afterEach, expect, test, vi } from 'vitest'

import { formatDay, formatLongDay, fromDayKey, nextDays, toDayKey } from './dates'

afterEach(() => vi.unstubAllEnvs())

test('shows the year only when it is another one', () => {
  const now = new Date(2026, 11, 27)
  expect(formatDay(new Date(2026, 11, 26), now)).toBe('26 Dec')
  expect(formatDay('2025-01-02', now)).toBe('2 Jan 2025')
})

test.each(['America/Los_Angeles', 'Europe/London', 'Asia/Karachi', 'Pacific/Auckland'])(
  'a day stays the same day in %s',
  (zone) => {
    vi.stubEnv('TZ', zone)
    expect(formatDay('2026-12-27', new Date(2026, 5, 1))).toBe('27 Dec')
    expect(formatLongDay('2026-12-27')).toBe('Sunday, 27 December')
    expect(toDayKey(fromDayKey('2026-12-27'))).toBe('2026-12-27')
  },
)

test('the next days go over the end of the year and a clock change', () => {
  vi.stubEnv('TZ', 'Europe/London')
  expect(nextDays('2026-12-30', 4)).toEqual(['2026-12-30', '2026-12-31', '2027-01-01', '2027-01-02'])
  expect(nextDays('2026-10-24', 3)).toEqual(['2026-10-24', '2026-10-25', '2026-10-26'])
})
