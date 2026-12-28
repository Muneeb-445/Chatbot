import { useId, useState } from 'react'

import { PasswordField } from '@/shared/ui/PasswordField'
import { TextField } from '@/shared/ui/TextField'

import { register } from '../api/authApi'
import { AuthForm } from '../components/AuthForm'
import { AuthLayout } from '../components/AuthLayout'
import { PasswordRules } from '../components/PasswordRules'
import { useAuthRequest } from '../hooks/useAuthRequest'
import { isPasswordAllowed } from '../passwordRules'

export default function RegisterPage() {
  const rulesId = useId()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [checked, setChecked] = useState(false)
  const { mutate, error, isPending } = useAuthRequest(register)

  const allowed = isPasswordAllowed(password)
  const same = password === confirmation

  function submit() {
    setChecked(true)
    if (email.trim() && allowed && same) mutate({ email, password })
  }

  return (
    <AuthLayout
      pageTitle="Create account"
      headline={['Less searching.', 'More doing.']}
      intro="Hand over the reading, the listing and the remembering. Keep the good part."
      title="Create your account"
      subtitle="Set up your details, then just ask."
      other={{ question: 'Already have an account?', label: 'Sign in', to: '/login' }}
    >
      <AuthForm
        error={error && error.message}
        submitLabel="Create account"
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
        <div>
          <PasswordField
            label="Password"
            name="password"
            autoComplete="new-password"
            aria-describedby={rulesId}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            error={checked && !allowed ? 'The password does not follow all the rules yet.' : undefined}
          />
          <PasswordRules id={rulesId} password={password} />
        </div>
        <TextField
          label="Confirm password"
          type="password"
          name="confirm-password"
          autoComplete="new-password"
          value={confirmation}
          onChange={(event) => setConfirmation(event.target.value)}
          error={checked && !same ? 'The passwords are different.' : undefined}
        />
      </AuthForm>
    </AuthLayout>
  )
}
