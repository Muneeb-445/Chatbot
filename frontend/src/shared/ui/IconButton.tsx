import type { ComponentProps } from 'react'

import styles from './IconButton.module.css'

type IconButtonProps = Omit<ComponentProps<'button'>, 'aria-label'> & {
  /** Read by screen readers, because an icon has no text. */
  label: string
}

export function IconButton({ label, type = 'button', className = '', ...props }: IconButtonProps) {
  return (
    <button
      type={type}
      aria-label={label}
      title={label}
      className={`${styles.button} ${className}`}
      {...props}
    />
  )
}
