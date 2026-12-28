import { createContext, useContext } from 'react'

import type { User } from '../types'

export type Session = {
  /** unknown: there is a token, but the server could not check it. */
  status: 'loading' | 'signedIn' | 'signedOut' | 'unknown'
  user: User | null
  /** True after the user signed out, false when the session ended by itself. */
  leftOnPurpose: boolean
  signIn: (token: string, user: User) => void
  /** Forget the session in this browser. */
  endSession: () => void
  /** Check the token again after "unknown". */
  retry: () => void
}

export const SessionContext = createContext<Session | null>(null)

export function useSession(): Session {
  const session = useContext(SessionContext)
  if (!session) throw new Error('useSession needs a SessionProvider above it.')
  return session
}

/** The signed-in user. Only for pages behind RequireAuth. */
export function useUser(): User {
  const { user } = useSession()
  if (!user) throw new Error('useUser needs a signed-in user.')
  return user
}
