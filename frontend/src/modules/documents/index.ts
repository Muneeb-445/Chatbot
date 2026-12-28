// Uploaded PDFs
import { lazy } from 'react'

export { useDocuments, useUpload } from './hooks/useDocuments'
export type { Document } from './types'

export const DocumentsPage = lazy(() => import('./pages/DocumentsPage'))
