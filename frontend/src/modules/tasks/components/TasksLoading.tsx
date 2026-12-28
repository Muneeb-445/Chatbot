import { Card } from '@/shared/ui/Card'
import { Skeleton } from '@/shared/ui/Skeleton'

import styles from './TasksLoading.module.css'

const ROWS = [
  ['34%', '62%'],
  ['28%', '56%'],
  ['22%', '58%'],
  ['30%', '48%'],
]

export function TasksLoading() {
  return (
    <div className={styles.loading}>
      <Skeleton width={56} />
      <Card>
        {ROWS.map(([title, description]) => (
          <div key={title} className={styles.row}>
            <Skeleton width={18} height={18} />
            <div className={styles.text}>
              <Skeleton width={title} />
              <Skeleton width={description} />
            </div>
          </div>
        ))}
      </Card>
    </div>
  )
}
