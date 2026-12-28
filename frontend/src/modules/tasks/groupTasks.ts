import { formatLongDay, type DayKey } from '@/shared/lib/dates'

import type { Task } from './types'

export type Group = { title: string; tasks: Task[]; late?: boolean }

/** Open tasks as shown on the page. Groups without tasks are left out. */
export function groupOpenTasks(open: Task[], today: DayKey): Group[] {
  const dated = open
    .filter((task) => task.due_date)
    .sort((a, b) => a.due_date!.localeCompare(b.due_date!))
  const groups: Group[] = [
    { title: 'Overdue', tasks: dated.filter((task) => task.due_date! < today), late: true },
    { title: 'Today', tasks: dated.filter((task) => task.due_date === today) },
    { title: 'Upcoming', tasks: dated.filter((task) => task.due_date! > today) },
    { title: 'No date', tasks: open.filter((task) => !task.due_date) },
  ]
  return groups.filter(({ tasks }) => tasks.length > 0)
}

/** The tasks of one day. */
export function groupOfDay(tasks: Task[], day: DayKey, today: DayKey): Group[] {
  const ofDay = tasks.filter((task) => task.due_date === day)
  if (ofDay.length === 0) return []
  return [{ title: day === today ? 'Today' : formatLongDay(day), tasks: ofDay }]
}

/** "1 due today, 3 to come." Tasks without a date are to come. */
export function describeOpenTasks(open: Task[], today: DayKey) {
  if (open.length === 0) return 'A clear day. What would you like to get done?'
  const late = open.filter(({ due_date }) => due_date && due_date < today).length
  const now = open.filter(({ due_date }) => due_date === today).length
  const later = open.length - late - now
  const parts = [
    late > 0 && `${late} overdue`,
    now > 0 ? `${now} due today` : 'nothing due today',
    later > 0 && `${later} to come`,
  ]
  const text = parts.filter(Boolean).join(', ')
  return `${text[0]?.toUpperCase()}${text.slice(1)}.`
}
