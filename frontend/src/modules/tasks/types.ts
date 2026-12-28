import type { components } from '@/shared/api/schema'
import type { DayKey } from '@/shared/lib/dates'

export type TaskStatus = 'open' | 'done'
export type Task = Omit<components['schemas']['TaskOut'], 'status'> & { status: TaskStatus }
export type TaskFields = { title: string; description: string; due_date: DayKey | null }
