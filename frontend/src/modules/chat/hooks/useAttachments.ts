import { useDocuments, useUpload } from '@/modules/documents'

import type { Attachment } from '../chatStore'
import { useChatStore } from './chatContext'

export type AttachedPdf = {
  id: number
  name: string
  status: 'reading' | 'ready' | 'failed'
  label: string
}

/** The PDFs of a message box with their state on the server. */
export function useAttachments(chatId: number | null, attachments: Attachment[]) {
  const store = useChatStore()
  const upload = useUpload()
  const { data: documents } = useDocuments(attachments.length > 0)

  const files = attachments.map(({ id, name, document, problem }): AttachedPdf => {
    if (problem) return { id, name, status: 'failed', label: problem }
    if (!document) return { id, name, status: 'reading', label: 'Uploading' }
    const { status, error_message } = documents?.find((d) => d.id === document.id) ?? document
    if (status === 'ready') return { id, name, status, label: 'Ready' }
    if (status === 'failed') return { id, name, status, label: error_message || 'Can’t be read' }
    return { id, name, status: 'reading', label: 'Reading' }
  })

  return {
    files,
    attach: (chosen: File[]) => {
      const uploads = upload(chosen)
      chosen.forEach((file, i) => {
        const started = uploads[i]
        if (started) store.attach(chatId, file.name, started)
      })
    },
    detach: (id: number) => store.detach(chatId, id),
  }
}

/** The assistant sees only text, so the names of the PDFs are part of the question. */
export function addFileNames(question: string, files: AttachedPdf[]) {
  const names = files.filter(({ status }) => status === 'ready').map(({ name }) => `"${name}"`)
  if (names.length === 0) return question
  return `${question}\n\nAttached PDF: ${names.join(', ')}`
}
