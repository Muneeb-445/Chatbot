import type { components } from '@/shared/api/schema'

export type DocumentStatus = 'uploading' | 'processing' | 'ready' | 'failed'
export type Document = Omit<components['schemas']['DocumentOut'], 'status'> & {
  status: DocumentStatus
}
