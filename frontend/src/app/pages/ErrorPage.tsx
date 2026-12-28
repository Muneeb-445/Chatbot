import { Button } from '@/shared/ui/Button'
import { EmptyState } from '@/shared/ui/EmptyState'

import styles from './message.module.css'

/** Shown when a page crashes, or when its code cannot be loaded. */
export function ErrorPage() {
  return (
    <div role="alert" className={styles.page}>
      <EmptyState title="This page stopped working">
        <p>Your data is safe. Loading the page again usually helps.</p>
        <Button className={styles.button} onClick={() => window.location.reload()}>
          Load again
        </Button>
      </EmptyState>
    </div>
  )
}
