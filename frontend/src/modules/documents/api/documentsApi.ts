import { api } from '@/shared/api/client'

import type { Document } from '../types'

export function fetchDocuments(signal?: AbortSignal) {
  return api<Document[]>('/api/documents', { signal })
}

export function uploadDocument(file: File) {
  const body = new FormData()
  body.append('file', file)
  return api<Document>('/api/documents', { method: 'POST', body })
}

/** Read a failed PDF again. */
export function retryDocument(id: number) {
  return api<Document>(`/api/documents/${id}/retry`, { method: 'POST' })
}

export function deleteDocument(id: number) {
  return api<unknown>(`/api/documents/${id}`, { method: 'DELETE' })
}
