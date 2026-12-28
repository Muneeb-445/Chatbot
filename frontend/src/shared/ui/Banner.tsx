import { CircleAlert } from 'lucide-react'
import type { ReactNode } from 'react'

import { Button } from './Button'
import styles from './Banner.module.css'

type BannerProps = {
  title?: string
  children: ReactNode
  /** Shows a "Try again" button. */
  onRetry?: () => void
  /** For narrow places: the button goes below the text. */
  stacked?: boolean
}

/** Something went wrong. Read aloud by screen readers when it appears. */
export function Banner({ title, children, onRetry, stacked = false }: BannerProps) {
  return (
    <div role="alert" className={`${styles.banner} ${stacked ? styles.stacked : ''}`}>
      <CircleAlert size={16} aria-hidden="true" className={styles.icon} />
      <div className={styles.content}>
        <div className={styles.text}>
          {title && <p className={styles.title}>{title}</p>}
          <p className={title ? styles.detail : undefined}>{children}</p>
        </div>
        {onRetry && <Button onClick={onRetry}>Try again</Button>}
      </div>
    </div>
  )
}
