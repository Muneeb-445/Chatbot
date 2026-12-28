import { api } from '@/shared/api/client'

import type { Task, TaskFields, TaskStatus } from '../types'

export function fetchTasks(signal?: AbortSignal) {
  return api<Task[]>('/api/tasks', { signal })
}

export function createTask(fields: TaskFields) {
  return api<Task>('/api/tasks', { method: 'POST', body: fields })
}

export function updateTask(id: number, changes: Partial<TaskFields & { status: TaskStatus }>) {
  return api<Task>(`/api/tasks/${id}`, { method: 'PATCH', body: changes })
}

/** Delete several tasks. Those that are gone already are no error. */
export function deleteTasks(ids: number[]) {
  return api<{ deleted_count: number }>('/api/tasks/bulk-delete', {
    method: 'POST',
    body: { task_ids: ids },
  })
}

export function deleteTask(id: number) {
  return api<unknown>(`/api/tasks/${id}`, { method: 'DELETE' })
}
