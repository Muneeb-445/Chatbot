import { useRef, useState, type SubmitEvent } from 'react'

import type { DayKey } from '@/shared/lib/dates'
import { Banner } from '@/shared/ui/Banner'
import { Button } from '@/shared/ui/Button'
import { Dialog, DialogActions } from '@/shared/ui/Dialog'
import { TextArea } from '@/shared/ui/TextArea'
import { TextField } from '@/shared/ui/TextField'

import { useSaveTask } from '../hooks/useTasks'
import type { Task } from '../types'
import styles from './TaskDialog.module.css'

type TaskDialogProps = {
  /** The task to change, or none for a new one. */
  task?: Task
  /** The date a new task starts with. */
  day?: DayKey | null
  onSaved: (task: Task) => void
  onClose: () => void
}

export function TaskDialog({ task, day = null, onSaved, onClose }: TaskDialogProps) {
  const { mutate, error, isPending } = useSaveTask(task?.id)
  const [title, setTitle] = useState(task?.title ?? '')
  const [description, setDescription] = useState(task?.description ?? '')
  const [dueDate, setDueDate] = useState(task ? (task.due_date ?? '') : (day ?? ''))
  const [checked, setChecked] = useState(false)
  const [dateError, setDateError] = useState('')
  const dateRef = useRef<HTMLInputElement>(null)

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    setChecked(true)
    // A half typed date has an empty value. Without this it would be saved as "no date"
    const badDate = dateRef.current?.validity.badInput ?? false
    setDateError(badDate ? 'This date is not complete.' : '')
    if (!title.trim() || badDate || isPending) return
    mutate({ title, description, due_date: dueDate || null }, { onSuccess: onSaved })
  }

  return (
    <Dialog open onClose={onClose} title={task ? 'Edit task' : 'New task'}>
      <form noValidate onSubmit={submit} className={styles.form}>
        {error && <Banner title="Not saved">{error.message}</Banner>}
        <TextField
          label="Title"
          maxLength={200}
          value={title}
          onChange={(event) => setTitle(event.target.value)}
          error={checked && !title.trim() ? 'Give the task a title.' : undefined}
        />
        <TextArea
          label="Description"
          maxLength={2000}
          value={description}
          onChange={(event) => setDescription(event.target.value)}
        />
        <TextField
          ref={dateRef}
          label="Date"
          type="date"
          max="9999-12-31"
          value={dueDate}
          onChange={(event) => {
            setDueDate(event.target.value)
            setDateError('')
          }}
          error={dateError || undefined}
        />
        <DialogActions>
          <Button variant="plain" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" disabled={isPending}>
            {task ? 'Save' : 'Add task'}
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  )
}
