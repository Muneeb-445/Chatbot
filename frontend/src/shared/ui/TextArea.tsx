import { useId, type ComponentProps } from 'react'

import styles from './TextField.module.css'

type TextAreaProps = ComponentProps<'textarea'> & { label: string }

/** A TextField with several lines. */
export function TextArea({ label, id, rows = 4, ...props }: TextAreaProps) {
  const ownId = useId()
  const inputId = id ?? ownId

  return (
    <div className={styles.field}>
      <label htmlFor={inputId} className={styles.label}>
        {label}
      </label>
      <div className={styles.box}>
        <textarea {...props} id={inputId} rows={rows} className={`${styles.input} ${styles.area}`} />
      </div>
    </div>
  )
}
