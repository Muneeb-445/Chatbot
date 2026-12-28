// Sign in, create account, and the session
import { lazy } from 'react'

export { GuestOnly, RequireAuth } from './components/guards'
export { SessionProvider } from './components/SessionProvider'
export { useSession, useUser } from './hooks/sessionContext'
export { useDeleteAccount, useSignOut } from './hooks/useAccount'

export const LoginPage = lazy(() => import('./pages/LoginPage'))
export const RegisterPage = lazy(() => import('./pages/RegisterPage'))
