import { useRef, useState } from 'react'

import { Banner } from '@/shared/ui/Banner'
import { Button } from '@/shared/ui/Button'
import { ConfirmDialog } from '@/shared/ui/ConfirmDialog'
import { PageHeader } from '@/shared/ui/PageHeader'
import { Skeleton } from '@/shared/ui/Skeleton'
import { useToast } from '@/shared/ui/toastContext'

import { DocumentCard, UploadingCard } from '../components/DocumentCard'
import { UploadArea } from '../components/UploadArea'
import { useDeleteDocument, useDocuments, useUpload, useUploads } from '../hooks/useDocuments'
import { useFileDrop } from '../hooks/useFileDrop'
import type { Document } from '../types'
import styles from './DocumentsPage.module.css'

export default function DocumentsPage() {
  const showToast = useToast()
  const { data: documents, isError, refetch } = useDocuments()
  const upload = useUpload()
  const { running, failed } = useUploads()
  const { isOver, handlers } = useFileDrop(upload)
  const deletion = useDeleteDocument()
  const [deleting, setDeleting] = useState<Document | null>(null)
  const fileInput = useRef<HTMLInputElement>(null)
  const chooseFile = () => fileInput.current?.click()

  function remove({ id }: Document) {
    deletion.mutate(id, {
      onSuccess: () => showToast('PDF deleted'),
      onError: (error) => showToast(error.message, 'danger'),
      onSettled: () => setDeleting(null),
    })
  }

  return (
    <div className={styles.page} {...handlers}>
      <PageHeader title="Documents">
        <Button variant="primary" onClick={chooseFile}>
          Upload PDF
        </Button>
      </PageHeader>
      <input
        ref={fileInput}
        type="file"
        accept=".pdf,application/pdf"
        multiple
        hidden
        aria-label="PDF files"
        onChange={(event) => {
          upload([...(event.target.files ?? [])])
          event.target.value = '' // so the same file can be chosen again
        }}
      />

      <div className={styles.scroll}>
        <div className={styles.content}>
          {failed.map(({ id, name, problem }) => (
            <Banner key={id} title={`${name} was not added`}>
              {problem}
            </Banner>
          ))}

          {documents ? (
            documents.length === 0 && running.length === 0 ? (
              <UploadArea first active={isOver} onClick={chooseFile} />
            ) : (
              <ul className={styles.grid}>
                {running.map(({ id, name }) => (
                  <UploadingCard key={`upload-${id}`} name={name} />
                ))}
                {documents.map((document) => (
                  <DocumentCard
                    key={document.id}
                    document={document}
                    onDelete={() => setDeleting(document)}
                  />
                ))}
                <li>
                  <UploadArea first={false} active={isOver} onClick={chooseFile} />
                </li>
              </ul>
            )
          ) : isError ? (
            <Banner title="Your documents can’t be loaded" onRetry={() => void refetch()}>
              Check your connection and try again.
            </Banner>
          ) : (
            <Loading />
          )}
        </div>
      </div>

      <ConfirmDialog
        open={deleting !== null}
        title="Delete this PDF?"
        description={`"${deleting?.filename}" will be removed, and Chat can no longer answer questions about it. This can’t be undone.`}
        confirmLabel="Delete PDF"
        busy={deletion.isPending}
        onConfirm={() => deleting && remove(deleting)}
        onClose={() => setDeleting(null)}
      />
    </div>
  )
}

function Loading() {
  return (
    <div role="status" aria-label="Loading your documents" className={styles.grid}>
      {['70%', '84%', '58%'].map((width) => (
        <div key={width} className={styles.loadingCard}>
          <div className={styles.loadingArt} />
          <Skeleton width={width} />
          <Skeleton width="40%" />
        </div>
      ))}
    </div>
  )
}
