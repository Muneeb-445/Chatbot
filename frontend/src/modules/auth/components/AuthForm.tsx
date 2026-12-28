import type { ReactNode, SubmitEvent } from 'react'

import { Banner } from '@/shared/ui/Banner'
import { Button } from '@/shared/ui/Button'

import styles from './AuthForm.module.css'

type AuthFormProps = {
  /** Shown above the fields. */
  error: string | null
  submitLabel: string
  sending: boolean
  onSubmit: () => void
  children: ReactNode
}

export function AuthForm({ error, submitLabel, sending, onSubmit, children }: AuthFormProps) {
  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!sending) onSubmit()
  }

  return (
    // noValidate: our own messages instead of the browser's
    <form noValidate onSubmit={submit} className={styles.form}>
      {error && (
        <div className={styles.error}>
          <Banner>{error}</Banner>
        </div>
      )}
      {children}
      <Button type="submit" variant="primary" size="lg" disabled={sending}>
        {submitLabel}
      </Button>
    </form>
  )
}
