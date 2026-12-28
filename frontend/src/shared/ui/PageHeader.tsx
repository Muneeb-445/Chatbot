import type { ReactNode } from 'react'

import styles from './PageHeader.module.css'

type PageHeaderProps = {
  title: string
  /** Buttons or text on the right. */
  children?: ReactNode
}

/** The bar at the top of every page. It also names the browser tab. */
export function PageHeader({ title, children }: PageHeaderProps) {
  return (
    <header className={styles.header}>
      <title>{`${title} · Personal Assistant`}</title>
      <h1 className={styles.title}>{title}</h1>
      {children}
    </header>
  )
}
