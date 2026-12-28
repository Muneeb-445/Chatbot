import { useNavigate } from 'react-router'

import type { NewChatState } from '@/shared/lib/newChat'
import { Button } from '@/shared/ui/Button'
import { Menu } from '@/shared/ui/Menu'
import { StatusDot } from '@/shared/ui/StatusDot'
import { useToast } from '@/shared/ui/toastContext'

import { formatSize } from '../files'
import { isReading, useRetryDocument } from '../hooks/useDocuments'
import type { Document } from '../types'
import { DocumentArt } from './DocumentArt'
import styles from './DocumentCard.module.css'

type DocumentCardProps = {
  document: Document
  onDelete: () => void
}

export function DocumentCard({ document, onDelete }: DocumentCardProps) {
  const { id, filename, file_size, page_count, status, error_message } = document
  const navigate = useNavigate()
  const showToast = useToast()
  const retry = useRetryDocument()
  const size = formatSize(file_size)
  const pages = `${page_count} ${page_count === 1 ? 'page' : 'pages'}`

  function ask() {
    const state: NewChatState = { question: `What are the main points of "${filename}"?` }
    void navigate('/chat', { state })
  }

  return (
    <li aria-label={filename} className={styles.card}>
      <DocumentArt />
      <div className={styles.body}>
        <p title={filename} className={styles.name}>
          {filename}
        </p>
        <p className={styles.size}>{status === 'ready' ? `${size}, ${pages}` : size}</p>
        <div role="status" className={styles.status}>
          {status === 'ready' && <StatusDot tone="success">Ready</StatusDot>}
          {status === 'failed' && <StatusDot tone="danger">{error_message}</StatusDot>}
          {isReading(document) && <StatusDot tone="warning">Reading</StatusDot>}
          {status === 'ready' && error_message && <p className={styles.warning}>{error_message}</p>}
        </div>
        <div className={styles.actions}>
          {status === 'ready' && (
            <Button className={styles.main} onClick={ask}>
              Ask about this
            </Button>
          )}
          {status === 'failed' && (
            <Button
              className={styles.main}
              disabled={retry.isPending}
              onClick={() =>
                retry.mutate(id, { onError: (error) => showToast(error.message, 'danger') })
              }
            >
              Try again
            </Button>
          )}
          {isReading(document) && <p className={styles.hint}>You can ask once it’s ready</p>}
          <Menu
            label={`Options for ${filename}`}
            items={[{ label: 'Delete', danger: true, onSelect: onDelete }]}
          />
        </div>
      </div>
    </li>
  )
}

/** A PDF that is still being sent. */
export function UploadingCard({ name }: { name: string }) {
  return (
    <li aria-label={name} className={styles.card}>
      <DocumentArt />
      <div className={styles.body}>
        <p title={name} className={styles.name}>
          {name}
        </p>
        <div role="status" className={styles.status}>
          <StatusDot tone="warning">Uploading</StatusDot>
        </div>
      </div>
    </li>
  )
}
