import { useId, type ComponentProps, type ReactNode } from 'react'

import styles from './TextField.module.css'

export type TextFieldProps = ComponentProps<'input'> & {
  label: string
  /** For a search field: only screen readers get the label. */
  hideLabel?: boolean
  error?: string
  /** Shown inside the input on the right, such as the Show button of a password. */
  action?: ReactNode
}

export function TextField({
  label,
  hideLabel = false,
  error,
  action,
  id,
  className = '',
  ...props
}: TextFieldProps) {
  const ownId = useId()
  const inputId = id ?? ownId
  const errorId = `${inputId}-error`
  const describedBy = [props['aria-describedby'], error && errorId].filter(Boolean).join(' ')

  return (
    <div className={`${styles.field} ${className}`}>
      {!hideLabel && (
        <label htmlFor={inputId} className={styles.label}>
          {label}
        </label>
      )}
      <div className={styles.box}>
        <input
          {...props}
          id={inputId}
          aria-label={hideLabel ? label : undefined}
          className={styles.input}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy || undefined}
        />
        {action}
      </div>
      {error && (
        <p id={errorId} className={styles.error}>
          {error}
        </p>
      )}
    </div>
  )
}
