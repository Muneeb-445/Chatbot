// The AI models and which one answers
import { lazy } from 'react'

export { getSelectedModel, useModels, useSelectModel } from './hooks/useModels'

export const ModelMenu = lazy(() => import('./components/ModelMenu'))
