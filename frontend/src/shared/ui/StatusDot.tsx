import type { ReactNode } from 'react'

import styles from './StatusDot.module.css'

type StatusDotProps = {
  tone: 'success' | 'warning' | 'danger'
  children: ReactNode
}

export function StatusDot({ tone, children }: StatusDotProps) {
  return <span className={`${styles.status} ${styles[tone]}`}>{children}</span>
}
