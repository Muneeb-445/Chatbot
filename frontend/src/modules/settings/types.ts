import type { components } from '@/shared/api/schema'

export type Memory = components['schemas']['MemoryOut']
export type AssistantStatus = 'connected' | 'not_connected' | 'mock'
