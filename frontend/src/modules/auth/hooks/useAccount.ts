import { useMutation } from '@tanstack/react-query'

import { deleteAccount, logout } from '../api/authApi'
import { useSession } from './sessionContext'

const LOGOUT_TIMEOUT = 3000

/** Sign out, also when the server does not answer: the user may be on a shared computer. */
export function useSignOut() {
  const { endSession } = useSession()
  return useMutation({
    mutationFn: () => logout(AbortSignal.timeout(LOGOUT_TIMEOUT)),
    onSettled: endSession,
    networkMode: 'always', // otherwise it would wait for the internet to come back
  })
}

/** Delete the account and everything in it. */
export function useDeleteAccount() {
  const { endSession } = useSession()
  return useMutation({ mutationFn: deleteAccount, onSuccess: endSession })
}
