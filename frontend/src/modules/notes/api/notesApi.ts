import { api } from '@/shared/api/client'

import type { Note, NoteText } from '../types'

export function fetchNotes(signal?: AbortSignal) {
  return api<Note[]>('/api/notes', { signal })
}

/** Notes with a similar meaning, best match first. */
export function searchNotes(query: string, signal?: AbortSignal) {
  return api<Note[]>(`/api/notes/search?${new URLSearchParams({ q: query })}`, { signal })
}

export function createNote(text: NoteText) {
  return api<Note>('/api/notes', { method: 'POST', body: text })
}

export function updateNote(id: number, changes: Partial<NoteText>) {
  return api<Note>(`/api/notes/${id}`, { method: 'PATCH', body: changes })
}

export function deleteNote(id: number) {
  return api<unknown>(`/api/notes/${id}`, { method: 'DELETE' })
}
