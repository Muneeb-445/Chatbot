import type { ComponentProps } from 'react'

import styles from './Button.module.css'

type ButtonProps = ComponentProps<'button'> & {
  /** primary: the main action. plain: text only. danger: deletes something. */
  variant?: 'primary' | 'outline' | 'plain' | 'danger' | 'danger-outline'
  size?: 'md' | 'lg'
}

export function Button({
  variant = 'outline',
  size = 'md',
  type = 'button',
  className = '',
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={`${styles.button} ${styles[variant]} ${styles[size]} ${className}`}
      {...props}
    />
  )
}
