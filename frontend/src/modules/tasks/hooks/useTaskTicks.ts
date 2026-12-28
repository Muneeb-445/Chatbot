import { useQueryClient, type QueryClient } from '@tanstack/react-query'
import { useEffect, useSyncExternalStore } from 'react'

import { useUser } from '@/modules/auth'
import { getToken } from '@/shared/api/token'
import { useToast, type ShowToast } from '@/shared/ui/toastContext'

import { TaskTicks } from '../taskTicks'
import { storeTask, TASKS_KEY } from './useTasks'

const ticksOfApp = new WeakMap<QueryClient, TaskTicks>()

/** One per session, so saving goes on when the user opens another page. */
function ticksFor(queryClient: QueryClient, userId: number, showToast: ShowToast) {
  let ticks = ticksOfApp.get(queryClient)
  if (ticks?.token !== getToken()) {
    ticks = new TaskTicks(userId, {
      onSaved: (task) => storeTask(queryClient, task),
      onRefused: (error) => showToast(error.message, 'danger'),
      onFinished: () => void queryClient.invalidateQueries({ queryKey: TASKS_KEY }),
    })
    ticksOfApp.set(queryClient, ticks)
  }
  return ticks as TaskTicks
}

/** Ticks that are not saved yet. Those of an earlier visit are sent once the tasks are loaded. */
export function useTaskTicks(tasksLoaded: boolean) {
  const queryClient = useQueryClient()
  const showToast = useToast()
  const { id: userId } = useUser()
  const ticks = ticksFor(queryClient, userId, showToast)

  useEffect(() => {
    if (!tasksLoaded) return
    const send = () => void ticks.send()
    send()
    window.addEventListener('online', send)
    return () => window.removeEventListener('online', send)
  }, [ticks, tasksLoaded])

  return { ticks, ...useSyncExternalStore(ticks.subscribe, ticks.getState) }
}
