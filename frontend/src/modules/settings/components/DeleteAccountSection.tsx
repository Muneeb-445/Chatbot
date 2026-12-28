import { useEffect, useRef, useState, type SubmitEvent } from 'react'

import { useDeleteAccount } from '@/modules/auth'
import { Button } from '@/shared/ui/Button'
import { PasswordField } from '@/shared/ui/PasswordField'
import { useToast } from '@/shared/ui/toastContext'

import styles from './DeleteAccountSection.module.css'
import { SettingsSection } from './SettingsSection'

/** Two steps: the button, and then the password. */
export function DeleteAccountSection() {
  const [asking, setAsking] = useState(false)
  const openButton = useRef<HTMLButtonElement>(null)
  const wasAsking = useRef(false)

  // The keyboard continues at the button after "Keep account"
  useEffect(() => {
    if (wasAsking.current && !asking) openButton.current?.focus()
    wasAsking.current = asking
  }, [asking])

  return (
    <SettingsSection
      title="Delete account"
      description={
        asking
          ? 'Your chats, tasks, notes and documents go too. This can’t be undone.'
          : 'Removes your chats, tasks, notes and documents.'
      }
      action={
        !asking && (
          <Button ref={openButton} variant="danger" onClick={() => setAsking(true)}>
            Delete account
          </Button>
        )
      }
    >
      {asking && <ConfirmForm onKeep={() => setAsking(false)} />}
    </SettingsSection>
  )
}

function ConfirmForm({ onKeep }: { onKeep: () => void }) {
  const { mutateAsync, error, isPending } = useDeleteAccount()
  const showToast = useToast()
  const [password, setPassword] = useState('')
  const [missing, setMissing] = useState(false)
  const form = useRef<HTMLFormElement>(null)

  useEffect(() => {
    form.current?.scrollIntoView?.({ block: 'nearest' })
    form.current?.querySelector('input')?.focus()
  }, [])

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    setMissing(!password)
    if (!password || isPending) return
    // Not mutate(): its callbacks are skipped, because the page closes with the session
    mutateAsync(password).then(
      () => showToast('Account deleted'),
      () => {}, // shown at the field
    )
  }

  return (
    <form ref={form} noValidate onSubmit={submit} className={styles.form}>
      <PasswordField
        label="Enter your password to confirm"
        autoComplete="current-password"
        value={password}
        onChange={(event) => setPassword(event.target.value)}
        error={missing && !password ? 'Enter your password.' : error?.message}
        className={styles.password}
      />
      <div className={styles.buttons}>
        <Button variant="plain" onClick={onKeep}>
          Keep account
        </Button>
        <Button type="submit" variant="danger-outline" disabled={isPending}>
          Delete forever
        </Button>
      </div>
    </form>
  )
}
