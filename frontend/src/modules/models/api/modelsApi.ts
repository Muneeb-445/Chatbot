import { api } from '@/shared/api/client'

import type { ModelChoice } from '../types'

export function fetchModels(signal?: AbortSignal) {
  return api<ModelChoice>('/api/models', { signal })
}

export function saveModel(id: string) {
  return api<ModelChoice>('/api/models/preferences', { method: 'PATCH', body: { model: id } })
}
