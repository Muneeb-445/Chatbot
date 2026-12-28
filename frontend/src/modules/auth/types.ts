import type { components } from '@/shared/api/schema'

export type User = components['schemas']['UserOut']
export type AuthResponse = components['schemas']['AuthResponse']
export type Credentials = { email: string; password: string }
