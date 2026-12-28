import { useId } from 'react'

import { Card } from '@/shared/ui/Card'

import type { Group } from '../groupTasks'
import type { Task, TaskStatus } from '../types'
import styles from './TaskGroup.module.css'
import { TaskItem } from './TaskItem'

type TaskGroupProps = Group & {
  onTick: (task: Task, status: TaskStatus) => void
  onEdit: (task: Task) => void
  onDelete: (task: Task) => void
}

export function TaskGroup({ title, tasks, late = false, ...actions }: TaskGroupProps) {
  const titleId = useId()

  return (
    <section aria-labelledby={titleId}>
      <h3 id={titleId} className={styles.title}>
        {title}
      </h3>
      <Card>
        {tasks.map((task) => (
          <TaskItem key={task.id} task={task} late={late} {...actions} />
        ))}
      </Card>
    </section>
  )
}
