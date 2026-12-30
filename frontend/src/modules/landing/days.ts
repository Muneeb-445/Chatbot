import { formatDay } from '@/shared/lib/dates'

/** The examples always look recent: "Today", or the day after so many days, such as "2 Jan". */
export function inDays(count: number) {
  if (count === 0) return 'Today'
  const now = new Date()
  const day = new Date(now.getFullYear(), now.getMonth(), now.getDate() + count)
  return formatDay(day, day)
}
