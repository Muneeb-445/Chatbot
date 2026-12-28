import type { ReactNode } from 'react'

import styles from './EmptyState.module.css'
import { Logo } from './Logo'

type EmptyStateProps = {
  title: string
  children: ReactNode
  mood?: 'ready' | 'happy'
  align?: 'left' | 'center'
}

export function EmptyState({ title, children, mood, align = 'left' }: EmptyStateProps) {
  return (
    <div className={`${styles.empty} ${styles[align]}`}>
      <Logo size={56} mood={mood} />
      <h2 className={styles.title}>{title}</h2>
      <div className={styles.text}>{children}</div>
    </div>
  )
}
