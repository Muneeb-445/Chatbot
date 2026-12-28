import type { ComponentProps } from 'react'

import styles from './Checkbox.module.css'

type CheckboxProps = Omit<ComponentProps<'input'>, 'type' | 'aria-label'> & {
  /** What is ticked, for screen readers. The visible text is next to the checkbox. */
  label: string
}

export function Checkbox({ label, className = '', ...props }: CheckboxProps) {
  return (
    <input
      {...props}
      type="checkbox"
      aria-label={label}
      className={`${styles.checkbox} ${className}`}
    />
  )
}
