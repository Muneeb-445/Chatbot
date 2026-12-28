import { Upload } from 'lucide-react'

import { Logo } from '@/shared/ui/Logo'

import { MAX_UPLOAD_MB } from '../files'
import styles from './UploadArea.module.css'

type UploadAreaProps = {
  /** There is no PDF yet: the area fills the page and explains what it is for. */
  first: boolean
  /** A file is being dragged over the page. */
  active: boolean
  onClick: () => void
}

export function UploadArea({ first, active, onClick }: UploadAreaProps) {
  const className = `${styles.area} ${first ? styles.first : ''} ${active ? styles.active : ''}`

  if (first) {
    return (
      <button type="button" onClick={onClick} className={className}>
        <Logo size={56} />
        <span className={styles.headline}>Skip the reading. Just ask.</span>
        <span className={styles.text}>
          Drop a PDF here, then ask about it in Chat. Every answer comes with page numbers.
        </span>
        <span className={styles.limit}>PDF, up to {MAX_UPLOAD_MB} MB</span>
      </button>
    )
  }
  return (
    <button type="button" onClick={onClick} className={className}>
      <Upload size={18} aria-hidden="true" className={styles.icon} />
      <span className={styles.title}>Add another PDF</span>
      <span className={styles.hint}>
        Drop it here, up to <span className={styles.number}>{MAX_UPLOAD_MB} MB</span>
      </span>
    </button>
  )
}
