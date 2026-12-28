import { useSignOut, useUser } from '@/modules/auth'
import { Button } from '@/shared/ui/Button'

import styles from './AccountHeader.module.css'

export function AccountHeader() {
  const { email } = useUser()
  const signOut = useSignOut()

  return (
    <div className={styles.account}>
      <span aria-hidden="true" className={styles.letter}>
        {email[0]?.toUpperCase()}
      </span>
      <div className={styles.text}>
        <p title={email} className={styles.email}>
          {email}
        </p>
        <p className={styles.device}>Signed in on this device</p>
      </div>
      <Button disabled={signOut.isPending} onClick={() => signOut.mutate()}>
        Sign out
      </Button>
    </div>
  )
}
