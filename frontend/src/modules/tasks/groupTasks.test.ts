import { expect, test } from 'vitest'

import { describeOpenTasks, groupOfDay, groupOpenTasks } from './groupTasks'
import type { Task } from './types'

const TODAY = '2026-12-31'

function task(id: number, due_date: string | null): Task {
  const time = '2026-12-01T10:00:00Z'
  return {
    id,
    title: `Task ${id}`,
    description: '',
    due_date,
    status: 'open',
    source: 'manual',
    created_at: time,
    updated_at: time,
  }
}

const summary = (...dates: (string | null)[]) =>
  describeOpenTasks(
    dates.map((date, i) => task(i, date)),
    TODAY,
  )

test('groups by day, over the end of the year', () => {
  const tasks = [
    task(1, null),
    task(2, '2027-01-02'),
    task(3, '2026-12-31'),
    task(4, '2027-01-01'), // tomorrow
    task(5, '2026-12-30'), // yesterday
    task(6, '2025-12-31'),
  ]
  const groups = groupOpenTasks(tasks, TODAY).map((g) => [g.title, g.tasks.map(({ id }) => id)])

  expect(groups).toEqual([
    ['Overdue', [6, 5]],
    ['Today', [3]],
    ['Upcoming', [4, 2]],
    ['No date', [1]],
  ])
})

test('empty groups are left out', () => {
  expect(groupOpenTasks([task(1, TODAY)], TODAY).map(({ title }) => title)).toEqual(['Today'])
  expect(groupOpenTasks([], TODAY)).toEqual([])
})

test('one day', () => {
  const tasks = [task(1, TODAY), task(2, '2027-01-01')]
  expect(groupOfDay(tasks, '2027-01-01', TODAY)).toEqual([
    { title: 'Friday, 1 January', tasks: [tasks[1]] },
  ])
  expect(groupOfDay(tasks, TODAY, TODAY)[0]?.title).toBe('Today')
  expect(groupOfDay(tasks, '2027-01-03', TODAY)).toEqual([])
})

test('describes the open tasks', () => {
  expect(summary(TODAY, '2027-01-01', null, null)).toBe('1 due today, 3 to come.')
  expect(summary(TODAY)).toBe('1 due today.')
  expect(summary(null)).toBe('Nothing due today, 1 to come.')
  expect(summary('2026-12-30', '2026-12-29', TODAY)).toBe('2 overdue, 1 due today.')
  expect(summary()).toBe('A clear day. What would you like to get done?')
})
