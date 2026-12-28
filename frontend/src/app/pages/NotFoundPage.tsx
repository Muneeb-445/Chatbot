import { Link } from 'react-router'

import { EmptyState } from '@/shared/ui/EmptyState'

import styles from './message.module.css'

export function NotFoundPage() {
  return (
    <main className={styles.page}>
      <title>Page not found · Personal Assistant</title>
      <EmptyState title="There is nothing here">
        This page does not exist. <Link to="/chat">Go to Chat</Link>
      </EmptyState>
    </main>
  )
}
