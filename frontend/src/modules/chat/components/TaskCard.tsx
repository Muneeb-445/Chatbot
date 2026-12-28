import { useNavigate } from 'react-router'

import { useDeleteTasks, useTasks } from '@/modules/tasks'
import { formatDay } from '@/shared/lib/dates'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { useToast } from '@/shared/ui/toastContext'

import type { CreatedTask } from '../types'
import styles from './TaskCard.module.css'

type TaskCardProps = {
  tasks: CreatedTask[]
  /** The answer is still being written, and may create more. */
  isRunning: boolean
}

/** The tasks that an answer has created. */
export function TaskCard({ tasks, isRunning }: TaskCardProps) {
  const { data: existing } = useTasks()
  const undo = useDeleteTasks()
  const showToast = useToast()
  const navigate = useNavigate()

  // A task can also be deleted on the Tasks page, or long ago in an old chat
  const isGone = ({ id }: CreatedTask) =>
    !isRunning && existing !== undefined && !existing.some((task) => task.id === id)
  const left = tasks.filter((task) => !isGone(task))
  const disabled = isRunning || undo.isPending

  const undoTasks = (list: CreatedTask[]) =>
    undo.mutate(
      list.map(({ id }) => id),
      { onError: (error) => showToast(error.message, 'danger') },
    )

  return (
    <Card role="group" aria-label="Created tasks">
      <div className={styles.header}>
        <p className={styles.count}>
          {tasks.length === 1 ? '1 task created' : `${tasks.length} tasks created`}
        </p>
        {tasks.length > 1 && left.length > 0 && (
          <Button
            variant="plain"
            disabled={disabled}
            onClick={() => undoTasks(left)}
            className={styles.undoAll}
          >
            Undo all
          </Button>
        )}
        <Button onClick={() => void navigate('/tasks')}>View tasks</Button>
      </div>
      {tasks.map((task) => (
        <div key={task.id} className={`${styles.task} ${isGone(task) ? styles.gone : ''}`}>
          <span className={styles.id}>{task.id}</span>
          <div className={styles.text}>
            <p className={styles.title}>{task.title}</p>
            {task.description && <p className={styles.detail}>{task.description}</p>}
            {task.due_date && <p className={styles.detail}>Due {formatDay(task.due_date)}</p>}
          </div>
          {isGone(task) ? (
            <span className={styles.undone}>Undone</span>
          ) : (
            <Button
              variant="plain"
              aria-label={`Undo: ${task.title}`}
              disabled={disabled}
              onClick={() => undoTasks([task])}
            >
              Undo
            </Button>
          )}
        </div>
      ))}
    </Card>
  )
}
