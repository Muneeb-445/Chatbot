import { useState } from 'react'

import { useToday } from '@/shared/hooks/useToday'
import { formatLongDay, nextDays, type DayKey } from '@/shared/lib/dates'
import { Banner } from '@/shared/ui/Banner'
import { Button } from '@/shared/ui/Button'
import { ConfirmDialog } from '@/shared/ui/ConfirmDialog'
import { EmptyState } from '@/shared/ui/EmptyState'
import { PageHeader } from '@/shared/ui/PageHeader'
import { SegmentedControl } from '@/shared/ui/SegmentedControl'
import { useToast } from '@/shared/ui/toastContext'

import { TaskDialog } from '../components/TaskDialog'
import { TaskGroup } from '../components/TaskGroup'
import { TasksLoading } from '../components/TasksLoading'
import { WeekStrip } from '../components/WeekStrip'
import { describeOpenTasks, groupOfDay, groupOpenTasks, type Group } from '../groupTasks'
import { useDeleteTask, useTasks } from '../hooks/useTasks'
import { useTaskTicks } from '../hooks/useTaskTicks'
import type { Task, TaskStatus } from '../types'
import styles from './TasksPage.module.css'

export default function TasksPage() {
  const today = useToday()
  const showToast = useToast()
  const { data, isError, refetch } = useTasks()
  const { ticks, unsaved, failed } = useTaskTicks(data !== undefined)
  const deletion = useDeleteTask()

  const [view, setView] = useState<TaskStatus>('open')
  const [chosenDay, setChosenDay] = useState<DayKey | null>(null)
  const [editing, setEditing] = useState<Task | 'new' | null>(null)
  const [deleting, setDeleting] = useState<Task | null>(null)

  // After midnight the chosen day may no longer be on the page
  const day = chosenDay && nextDays(today, 7).includes(chosenDay) ? chosenDay : null
  // Ticks show at once, before the server has them
  const tasks = data?.map((task) => ({ ...task, status: unsaved[task.id] ?? task.status }))
  const open = tasks?.filter(({ status }) => status === 'open') ?? []
  const done = tasks?.filter(({ status }) => status === 'done') ?? []

  function afterSave() {
    showToast(editing === 'new' ? 'Task added' : 'Task saved')
    if (editing === 'new') setView('open')
    setEditing(null)
  }

  function remove(task: Task) {
    deletion.mutate(task.id, {
      onSuccess: () => {
        ticks.forget(task.id)
        showToast('Task deleted')
      },
      onError: (error) => showToast(error.message, 'danger'),
      onSettled: () => setDeleting(null),
    })
  }

  return (
    <>
      <PageHeader title="Tasks">
        <Button variant="primary" onClick={() => setEditing('new')}>
          New task
        </Button>
      </PageHeader>
      <div className={styles.scroll}>
        <div className={styles.content}>
          <div className={styles.top}>
            <div>
              <h2 className={styles.today}>{formatLongDay(today)}</h2>
              {(tasks || !isError) && (
                <p role="status" className={styles.summary}>
                  {tasks ? describeOpenTasks(open, today) : 'Getting your list ready.'}
                </p>
              )}
            </div>
            {tasks && tasks.length > 0 && (
              <SegmentedControl
                label="Show"
                options={[
                  { value: 'open', label: 'Open', count: open.length },
                  { value: 'done', label: 'Done', count: done.length },
                ]}
                value={view}
                onChange={setView}
              />
            )}
          </div>

          {tasks && tasks.length > 0 && (
            <WeekStrip today={today} open={open} selected={day} onSelect={setChosenDay} />
          )}
          {failed && (
            <Banner title="Changes aren’t saving" onRetry={() => void ticks.send()}>
              You can keep working. Your last change is kept on this device.
            </Banner>
          )}

          {tasks ? (
            <Groups
              groups={groupsFor(view, view === 'open' ? open : done, day, today)}
              nothing={tasks.length === 0 || (view === 'open' && !day) ? 'plate' : view}
              day={day}
              onTick={(task, status) => ticks.tick(task.id, status)}
              onEdit={setEditing}
              onDelete={setDeleting}
            />
          ) : isError ? (
            <Banner title="Your tasks can’t be loaded" onRetry={() => void refetch()}>
              Check your connection and try again.
            </Banner>
          ) : (
            <TasksLoading />
          )}
        </div>
      </div>

      {editing && (
        <TaskDialog
          task={editing === 'new' ? undefined : editing}
          day={day}
          onSaved={afterSave}
          onClose={() => setEditing(null)}
        />
      )}
      <ConfirmDialog
        open={deleting !== null}
        title="Delete this task?"
        description={`"${deleting?.title}" will be removed. This can’t be undone.`}
        confirmLabel="Delete task"
        busy={deletion.isPending}
        onConfirm={() => deleting && remove(deleting)}
        onClose={() => setDeleting(null)}
      />
    </>
  )
}

function groupsFor(view: TaskStatus, tasks: Task[], day: DayKey | null, today: DayKey): Group[] {
  if (day) return groupOfDay(tasks, day, today)
  if (view === 'open') return groupOpenTasks(tasks, today)
  if (tasks.length === 0) return []
  const lastFirst = tasks.toSorted((a, b) => b.updated_at.localeCompare(a.updated_at))
  return [{ title: 'Done', tasks: lastFirst }]
}

type GroupsProps = {
  groups: Group[]
  /** What to say when there is no task to show. */
  nothing: 'plate' | TaskStatus
  day: DayKey | null
  onTick: (task: Task, status: TaskStatus) => void
  onEdit: (task: Task) => void
  onDelete: (task: Task) => void
}

function Groups({ groups, nothing, day, ...actions }: GroupsProps) {
  if (groups.length > 0) {
    return groups.map((group) => <TaskGroup key={group.title} {...group} {...actions} />)
  }
  if (nothing === 'plate') {
    return (
      <div className={styles.empty}>
        <EmptyState title="Nothing on your plate" mood="happy">
          Add one here, or ask for several at once in Chat.
        </EmptyState>
      </div>
    )
  }
  const what = nothing === 'open' ? 'Nothing to do' : 'Nothing done'
  return (
    <p className={styles.nothing}>{day ? `${what} for ${formatLongDay(day)}.` : `${what} yet.`}</p>
  )
}
