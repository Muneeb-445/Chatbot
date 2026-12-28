import {
  useMutation,
  useMutationState,
  useQuery,
  useQueryClient,
  type QueryClient,
} from '@tanstack/react-query'

import { deleteDocument, fetchDocuments, retryDocument, uploadDocument } from '../api/documentsApi'
import { findFileProblem } from '../files'
import type { Document } from '../types'

const DOCUMENTS_KEY = ['documents']
const UPLOAD_KEY = ['documents', 'upload']
const CHECK_EVERY = 1500

export function isReading({ status }: Document) {
  return status === 'uploading' || status === 'processing'
}

/** All PDFs, newest first. Asks again and again while the server is reading one. */
export function useDocuments(enabled = true) {
  return useQuery({
    enabled,
    queryKey: DOCUMENTS_KEY,
    queryFn: ({ signal }) => fetchDocuments(signal),
    refetchInterval: ({ state }) => (state.data?.some(isReading) ? CHECK_EVERY : false),
  })
}

function refresh(queryClient: QueryClient) {
  return queryClient.invalidateQueries({ queryKey: DOCUMENTS_KEY, exact: true })
}

/**
 * Upload PDFs one after another. It goes on when the user opens another page. Returns a promise
 * for each file; failures are also in useUploads, so they may be ignored.
 */
export function useUpload() {
  const queryClient = useQueryClient()
  const { mutateAsync } = useMutation({
    mutationKey: UPLOAD_KEY,
    scope: { id: 'upload' }, // one at a time
    mutationFn: async (file: File) => {
      const problem = findFileProblem(file)
      if (problem) throw new Error(problem)
      return uploadDocument(file)
    },
    onSuccess: () => refresh(queryClient),
  })

  return (files: File[]) => {
    forgetFailedUploads(queryClient)
    return files.map((file) => {
      const upload = mutateAsync(file)
      upload.catch(() => {})
      return upload
    })
  }
}

function forgetFailedUploads(queryClient: QueryClient) {
  const cache = queryClient.getMutationCache()
  cache
    .findAll({ mutationKey: UPLOAD_KEY, status: 'error' })
    .forEach((mutation) => cache.remove(mutation))
}

/** Uploads on their way, and those that failed since the last upload. */
export function useUploads() {
  const uploads = useMutationState({
    filters: { mutationKey: UPLOAD_KEY },
    select: ({ mutationId, state }) => ({
      id: mutationId,
      name: (state.variables as File).name,
      status: state.status,
      problem: state.error?.message,
    }),
  })
  return {
    running: uploads.filter(({ status }) => status === 'pending'),
    failed: uploads.filter(({ status }) => status === 'error'),
  }
}

export function useRetryDocument() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: retryDocument,
    // Also after a failure: another tab may have been faster
    onSettled: () => refresh(queryClient),
  })
}

export function useDeleteDocument() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: deleteDocument,
    onSuccess: (_, id) => {
      queryClient.setQueryData<Document[]>(DOCUMENTS_KEY, (old) => old?.filter((d) => d.id !== id))
      void refresh(queryClient)
    },
  })
}
