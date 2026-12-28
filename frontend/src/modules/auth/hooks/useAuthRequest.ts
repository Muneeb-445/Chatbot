import { useMutation } from '@tanstack/react-query'

import type { AuthResponse, Credentials } from '../types'
import { useSession } from './sessionContext'

/** Sign in or create an account. After success, GuestOnly opens the page the user asked for. */
export function useAuthRequest(send: (credentials: Credentials) => Promise<AuthResponse>) {
  const { signIn } = useSession()
  return useMutation({
    mutationFn: send,
    onSuccess: ({ access_token, user }) => signIn(access_token, user),
  })
}
