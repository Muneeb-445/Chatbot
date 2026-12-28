import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'

import { createTask, deleteTask, deleteTasks, fetchTasks, updateTask } from '../api/tasksApi'
import type { Task, TaskFields } from '../types'

export const TASKS_KEY = ['tasks']

/** All tasks of the user, open and done. */
export function useTasks() {
  return useQuery({ queryKey: TASKS_KEY, queryFn: ({ signal }) => fetchTasks(signal) })
}

/** Put a task from the server into the list. After sign-out there is no list, and it stays empty. */
export function storeTask(queryClient: QueryClient, saved: Task) {
  queryClient.setQueryData<Task[]>(TASKS_KEY, (tasks) =>
    tasks?.some(({ id }) => id === saved.id)
      ? tasks.map((task) => (task.id === saved.id ? saved : task))
      : tasks && [saved, ...tasks],
  )
}

/** Create a task, or change the one with this ID. */
export function useSaveTask(id: number | undefined) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (fields: TaskFields) =>
      id === undefined ? createTask(fields) : updateTask(id, fields),
    onSuccess: (saved) => {
      storeTask(queryClient, saved)
      void queryClient.invalidateQueries({ queryKey: TASKS_KEY })
    },
  })
}

/** Delete several tasks and return how many there were. */
export function useDeleteTasks() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (ids: number[]) => (await deleteTasks(ids)).deleted_count,
    onSuccess: (_, ids) => {
      queryClient.setQueryData<Task[]>(TASKS_KEY, (tasks) =>
        tasks?.filter((task) => !ids.includes(task.id)),
      )
      void queryClient.invalidateQueries({ queryKey: TASKS_KEY })
    },
  })
}

export function useDeleteTask() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: deleteTask,
    onSuccess: (_, id) => {
      queryClient.setQueryData<Task[]>(TASKS_KEY, (tasks) => tasks?.filter((t) => t.id !== id))
      void queryClient.invalidateQueries({ queryKey: TASKS_KEY })
    },
  })
}
