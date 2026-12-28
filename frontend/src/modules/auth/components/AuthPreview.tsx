import { Check } from 'lucide-react'

import { Logo } from '@/shared/ui/Logo'

import styles from './AuthPreview.module.css'

const TASKS = [
  { title: 'Read the returns section', done: true },
  { title: 'Agree who approves refunds', done: false },
  { title: 'Share the final version', done: false },
]

/** A picture of a chat, not a real one, so screen readers skip it. */
export function AuthPreview() {
  return (
    <div aria-hidden="true" className={styles.preview}>
      <p className={styles.question}>Turn the policy manual into tasks</p>
      <div className={styles.reply}>
        <Logo size={28} />
        <div className={styles.card}>
          <div className={styles.row}>
            <span className={styles.summary}>Done. Three things to do.</span>
            <span className={styles.pages}>p. 2, 4, 5</span>
          </div>
          {TASKS.map(({ title, done }) => (
            <div key={title} className={`${styles.row} ${done ? styles.done : ''}`}>
              <span className={styles.box}>{done && <Check size={12} strokeWidth={3} />}</span>
              <span>{title}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
