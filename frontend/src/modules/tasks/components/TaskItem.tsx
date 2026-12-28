import { formatDay } from '@/shared/lib/dates'
import { Checkbox } from '@/shared/ui/Checkbox'
import { Menu } from '@/shared/ui/Menu'

import type { Task, TaskStatus } from '../types'
import styles from './TaskItem.module.css'

type TaskItemProps = {
  task: Task
  /** Its day has passed. */
  late: boolean
  onTick: (task: Task, status: TaskStatus) => void
  onEdit: (task: Task) => void
  onDelete: (task: Task) => void
}

export function TaskItem({ task, late, onTick, onEdit, onDelete }: TaskItemProps) {
  const done = task.status === 'done'

  return (
    <div role="group" aria-label={task.title} className={styles.task}>
      <Checkbox
        label={`Done: ${task.title}`}
        checked={done}
        onChange={() => onTick(task, done ? 'open' : 'done')}
      />
      <div className={styles.text}>
        <p className={`${styles.title} ${done ? styles.done : ''}`}>{task.title}</p>
        {task.description && <p className={styles.description}>{task.description}</p>}
      </div>
      {task.due_date && (
        <time dateTime={task.due_date} className={`${styles.date} ${late ? styles.late : ''}`}>
          {formatDay(task.due_date)}
        </time>
      )}
      <div className={styles.menu}>
        <Menu
          label={`Options for ${task.title}`}
          items={[
            { label: 'Edit', onSelect: () => onEdit(task) },
            { label: 'Delete', danger: true, onSelect: () => onDelete(task) },
          ]}
        />
      </div>
    </div>
  )
}
