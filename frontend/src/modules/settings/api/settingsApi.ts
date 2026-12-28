import { api } from '@/shared/api/client'

import type { AssistantStatus, Memory } from '../types'

export async function fetchAssistantStatus(signal?: AbortSignal) {
  const { status } = await api<{ status: AssistantStatus }>('/api/assistant/status', { signal })
  return status
}

export function fetchMemories(signal?: AbortSignal) {
  return api<Memory[]>('/api/memories', { signal })
}

export function deleteMemory(id: number) {
  return api<unknown>(`/api/memories/${id}`, { method: 'DELETE' })
}

export function clearMemories() {
  return api<unknown>('/api/memories', { method: 'DELETE' })
}
