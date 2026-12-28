import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'

import { setSessionExpiredHandler } from '@/shared/api/client'
import { getToken, setToken } from '@/shared/api/token'
import { clearUserStorage } from '@/shared/lib/userStorage'

import { fetchMe } from '../api/authApi'
import { SessionContext, type Session } from '../hooks/sessionContext'

type State = Pick<Session, 'status' | 'user' | 'leftOnPurpose'>

const LOADING: State = { status: 'loading', user: null, leftOnPurpose: false }
const SIGNED_OUT: State = { status: 'signedOut', user: null, leftOnPurpose: false }

export function SessionProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [state, setState] = useState<State>(() => (getToken() ? LOADING : SIGNED_OUT))

  const clear = useCallback(
    (leftOnPurpose: boolean) => {
      setToken(null)
      // An expired session keeps unsaved changes for the same user, who can sign in again
      if (leftOnPurpose) clearUserStorage()
      setState({ ...SIGNED_OUT, leftOnPurpose })
      queryClient.clear() // the next user must not see this user's data
    },
    [queryClient],
  )

  useEffect(() => setSessionExpiredHandler(() => clear(false)), [clear])

  // After a page load there may be a token, but it is not known whose, or if it is still valid
  const { status } = state
  useEffect(() => {
    if (status !== 'loading') return
    const controller = new AbortController()
    fetchMe(controller.signal).then(
      (user) => {
        if (!controller.signal.aborted) {
          setState({ status: 'signedIn', user, leftOnPurpose: false })
        }
      },
      () => {
        // A refused token was already handled by clear(). Otherwise keep it: the server may be down
        if (!controller.signal.aborted && getToken()) setState({ ...LOADING, status: 'unknown' })
      },
    )
    return () => controller.abort()
  }, [status])

  const session = useMemo<Session>(
    () => ({
      ...state,
      signIn: (token, user) => {
        queryClient.clear()
        setToken(token)
        setState({ status: 'signedIn', user, leftOnPurpose: false })
      },
      endSession: () => clear(true),
      retry: () => setState(LOADING),
    }),
    [state, clear, queryClient],
  )

  return <SessionContext value={session}>{children}</SessionContext>
}
