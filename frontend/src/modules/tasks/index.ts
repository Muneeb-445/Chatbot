// Tasks
import { lazy } from 'react'

export { storeTask, useDeleteTasks, useTasks } from './hooks/useTasks'
export type { Task } from './types'

export const TasksPage = lazy(() => import('./pages/TasksPage'))
