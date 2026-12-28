import { ApiError } from '@/shared/api/errors'
import { getToken } from '@/shared/api/token'
import { keepForUser, readForUser } from '@/shared/lib/userStorage'

import { updateTask } from './api/tasksApi'
import type { Task, TaskStatus } from './types'

const STORAGE_NAME = 'unsaved_ticks'

export type TicksState = {
  /** Task ID -> the status the user chose, until the server has it. */
  unsaved: Record<string, TaskStatus>
  failed: boolean
}

type TicksEvents = {
  onSaved: (task: Task) => void
  /** The server said no, so the tick is taken back. */
  onRefused: (error: ApiError) => void
  /** Everything is saved. */
  onFinished: () => void
}

/**
 * Ticked and unticked tasks, and the saving of them.
 *
 * The page shows a tick at once. Without a connection it is kept in this browser and sent
 * later. Ticks are sent one after another, so the last one of a task always wins.
 */
export class TaskTicks {
  readonly token = getToken()
  private state: TicksState
  private sending = false
  private readonly userId: number
  private readonly events: TicksEvents
  private readonly listeners = new Set<() => void>()

  constructor(userId: number, events: TicksEvents) {
    this.userId = userId
    this.events = events
    this.state = { unsaved: readTicks(userId), failed: false }
  }

  getState = () => this.state

  subscribe = (listener: () => void) => {
    this.listeners.add(listener)
    return () => {
      this.listeners.delete(listener)
    }
  }

  tick(id: number, status: TaskStatus) {
    this.keep({ ...this.state.unsaved, [id]: status })
    void this.send()
  }

  /** The task is deleted. */
  forget(id: number) {
    const { [id]: _, ...rest } = this.state.unsaved
    this.keep(rest)
  }

  /** Send what is not saved yet. */
  async send() {
    if (this.sending) return // the loop below also sends newer ticks
    this.sending = true
    let next = this.next()
    const hadWork = next !== undefined
    while (next) {
      const [id, status] = next
      try {
        const task = await updateTask(id, { status })
        if (!this.isCurrent()) return
        this.events.onSaved(task)
        if (this.state.unsaved[id] === status) this.forget(id)
      } catch (error) {
        if (!this.isCurrent()) return
        if (!isRefusal(error)) {
          this.update({ failed: true })
          break
        }
        this.forget(id)
        this.events.onRefused(error)
      }
      next = this.next()
    }
    this.sending = false
    if (hadWork && !next) {
      this.update({ failed: false })
      this.events.onFinished()
    }
  }

  private next() {
    if (!this.isCurrent()) return undefined
    const [entry] = Object.entries(this.state.unsaved)
    return entry && ([Number(entry[0]), entry[1]] as const)
  }

  /** Another user may be signed in by now. */
  private isCurrent() {
    return getToken() === this.token
  }

  private keep(unsaved: TicksState['unsaved']) {
    const isEmpty = Object.keys(unsaved).length === 0
    this.update({ unsaved, failed: this.state.failed && !isEmpty })
    keepForUser(STORAGE_NAME, this.userId, isEmpty ? null : unsaved)
  }

  private update(changes: Partial<TicksState>) {
    this.state = { ...this.state, ...changes }
    this.listeners.forEach((listener) => listener())
  }
}

/** No, such as for a deleted task. A lost connection or a broken server may work later. */
function isRefusal(error: unknown): error is ApiError {
  return error instanceof ApiError && error.status >= 400 && error.status < 500
}

function readTicks(userId: number): TicksState['unsaved'] {
  const stored = readForUser(STORAGE_NAME, userId)
  if (typeof stored !== 'object' || stored === null) return {}
  return Object.fromEntries(
    Object.entries(stored).filter(
      (entry): entry is [string, TaskStatus] => entry[1] === 'open' || entry[1] === 'done',
    ),
  )
}
