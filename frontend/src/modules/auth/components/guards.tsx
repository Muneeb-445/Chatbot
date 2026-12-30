import { Navigate, Outlet, useLocation } from 'react-router'

import { Banner } from '@/shared/ui/Banner'
import { Logo } from '@/shared/ui/Logo'

import { useSession } from '../hooks/sessionContext'
import styles from './guards.module.css'

type ReturnState = { from?: string } | null

/** Pages inside are for signed-in users. Others go to the sign-in page, and come back after it. */
export function RequireAuth() {
  const { status, leftOnPurpose, retry } = useSession()
  const { pathname, search } = useLocation()

  if (status === 'signedIn') return <Outlet />
  if (status === 'signedOut') {
    // After signing out, another user may be next, who has nothing to do with this page
    const state: ReturnState = leftOnPurpose ? null : { from: pathname + search }
    return <Navigate to="/login" replace state={state} />
  }
  return (
    <main className={styles.center}>
      {status === 'loading' ? (
        <Logo size={40} />
      ) : (
        <Banner title="Can’t reach the server" onRetry={retry}>
          You are still signed in. Check your connection and try again.
        </Banner>
      )}
    </main>
  )
}

/** The page for visitors. Everybody with a session goes to the app, which also checks it. */
export function VisitorsOnly() {
  const { status } = useSession()
  return status === 'signedOut' ? <Outlet /> : <Navigate to="/chat" replace />
}

/** The sign-in pages. Signed-in users go to the page they asked for. */
export function GuestOnly() {
  const { status } = useSession()
  // Set by RequireAuth, so this is always a page of this app
  const { state } = useLocation() as { state: ReturnState }

  if (status === 'signedIn') return <Navigate to={state?.from ?? '/chat'} replace />
  return <Outlet />
}
