/**
 * A day without a time, such as "2026-12-27". Comparing two of them as text gives the right order.
 * JavaScript reads this text as midnight in London, which is another day in some countries, so
 * always use fromDayKey for it.
 */
export type DayKey = string

export function toDayKey(date: Date): DayKey {
  const month = `${date.getMonth() + 1}`.padStart(2, '0')
  const day = `${date.getDate()}`.padStart(2, '0')
  return `${`${date.getFullYear()}`.padStart(4, '0')}-${month}-${day}`
}

export function fromDayKey(key: DayKey): Date {
  const [year = 0, month = 1, day = 1] = key.split('-').map(Number)
  return new Date(year, month - 1, day)
}

/** The day and the ones after it, over the end of a month or year. */
export function nextDays(from: DayKey, count: number): DayKey[] {
  const start = fromDayKey(from)
  return Array.from({ length: count }, (_, i) =>
    toDayKey(new Date(start.getFullYear(), start.getMonth(), start.getDate() + i)),
  )
}

/** "27 Dec", or "27 Dec 2025" when it is not this year. */
export function formatDay(value: string | Date, now = new Date()) {
  const date = typeof value === 'string' && value.length === 10 ? fromDayKey(value) : new Date(value)
  return date.toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: date.getFullYear() === now.getFullYear() ? undefined : 'numeric',
  })
}

/** "Sunday, 27 December" */
export function formatLongDay(key: DayKey) {
  const date = fromDayKey(key)
  const weekday = date.toLocaleDateString('en-GB', { weekday: 'long' })
  return `${weekday}, ${date.toLocaleDateString('en-GB', { day: 'numeric', month: 'long' })}`
}
