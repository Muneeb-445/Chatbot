import { Skeleton } from '@/shared/ui/Skeleton'

import styles from './NotesLoading.module.css'

const ROWS = [
  ['58%', '86%'],
  ['48%', '78%'],
  ['62%', '82%'],
  ['40%', '70%'],
]

export function ListLoading() {
  return (
    <div role="status" aria-label="Loading your notes" className={styles.list}>
      {ROWS.map(([title, preview]) => (
        <div key={title} className={styles.row}>
          <Skeleton width={title} />
          <Skeleton width={preview} />
        </div>
      ))}
    </div>
  )
}

export function EditorLoading() {
  return (
    <div className={styles.editor}>
      <Skeleton width={240} height={20} />
      <Skeleton width="72%" />
      <Skeleton width="64%" />
      <Skeleton width="40%" />
    </div>
  )
}
