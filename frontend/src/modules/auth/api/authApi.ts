import { api } from '@/shared/api/client'

import type { AuthResponse, Credentials, User } from '../types'

export function fetchMe(signal?: AbortSignal) {
  return api<User>('/api/auth/me', { signal })
}

export function login(credentials: Credentials) {
  return api<AuthResponse>('/api/auth/login', { method: 'POST', body: credentials })
}

export function register(credentials: Credentials) {
  return api<AuthResponse>('/api/auth/register', { method: 'POST', body: credentials })
}

/** Make the token useless on the server. */
export function logout(signal: AbortSignal) {
  return api<unknown>('/api/auth/logout', { method: 'POST', signal })
}

export function deleteAccount(password: string) {
  return api<unknown>('/api/auth/account', { method: 'DELETE', body: { password } })
}
