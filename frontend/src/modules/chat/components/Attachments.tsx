import { FileText, X } from 'lucide-react'

import { IconButton } from '@/shared/ui/IconButton'
import { StatusDot } from '@/shared/ui/StatusDot'

import type { AttachedPdf } from '../hooks/useAttachments'
import styles from './Attachments.module.css'

type AttachmentsProps = { files: AttachedPdf[]; onRemove: (id: number) => void }

/** The PDFs in the message box, and whether the assistant can use them yet. */
export function Attachments({ files, onRemove }: AttachmentsProps) {
  return (
    <ul aria-label="Attached PDFs" className={styles.files}>
      {files.map(({ id, name, status, label }) => (
        <li key={id} className={styles.file}>
          <FileText size={14} aria-hidden="true" className={styles.icon} />
          <span title={name} className={styles.name}>
            {name}
          </span>
          <span role="status" className={styles.status}>
            <StatusDot tone={TONES[status]}>{label}</StatusDot>
          </span>
          <IconButton label={`Remove ${name}`} onClick={() => onRemove(id)}>
            <X size={14} aria-hidden="true" />
          </IconButton>
        </li>
      ))}
    </ul>
  )
}

const TONES = { reading: 'warning', ready: 'success', failed: 'danger' } as const
