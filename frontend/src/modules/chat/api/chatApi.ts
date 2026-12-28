import { api } from '@/shared/api/client'

import type { Conversation, ConversationDetail } from '../types'

export function fetchConversations(signal?: AbortSignal) {
  return api<Conversation[]>('/api/conversations', { signal })
}

export function fetchConversation(id: number, signal?: AbortSignal) {
  return api<ConversationDetail>(`/api/conversations/${id}`, { signal })
}

export function renameConversation(id: number, title: string) {
  return api<Conversation>(`/api/conversations/${id}`, { method: 'PATCH', body: { title } })
}

export function deleteNotes(ids: number[]) {
  return api<{ deleted_count: number }>('/api/notes/bulk-delete', {
    method: 'POST',
    body: { note_ids: ids },
  })
}

export function deleteConversation(id: number) {
  return api<unknown>(`/api/conversations/${id}`, { method: 'DELETE' })
}
