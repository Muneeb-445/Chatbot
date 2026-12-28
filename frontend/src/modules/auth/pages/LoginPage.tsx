import { useState } from 'react'

import { ApiError } from '@/shared/api/errors'
import { PasswordField } from '@/shared/ui/PasswordField'
import { TextField } from '@/shared/ui/TextField'

import { login } from '../api/authApi'
import { AuthForm } from '../components/AuthForm'
import { AuthLayout } from '../components/AuthLayout'
import { useAuthRequest } from '../hooks/useAuthRequest'

export default function LoginPage() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [checked, setChecked] = useState(false)
  const { mutate, error, isPending } = useAuthRequest(login)

  function submit() {
    setChecked(true)
    if (email.trim() && password) mutate({ email, password })
  }

  return (
    <AuthLayout
      pageTitle="Sign in"
      headline={['Ask once.', 'Consider it done.']}
      intro="Your chats, tasks, notes and documents, looked after by one assistant."
      title="Welcome back"
      subtitle="Sign in and pick up where you left off."
      other={{ question: 'New here?', label: 'Create an account', to: '/register' }}
    >
      <AuthForm
        error={error && messageOf(error)}
        submitLabel="Sign in"
        sending={isPending}
        onSubmit={submit}
      >
        <TextField
          label="Email"
          type="email"
          name="email"
          autoComplete="username"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          error={checked && !email.trim() ? 'Enter your email.' : undefined}
        />
        <PasswordField
          label="Password"
          name="password"
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          error={checked && !password ? 'Enter your password.' : undefined}
        />
      </AuthForm>
    </AuthLayout>
  )
}

function messageOf(error: Error) {
  if (error instanceof ApiError && error.status === 401) {
    return 'That email and password don’t match. Check both and try again.'
  }
  return error.message
}
