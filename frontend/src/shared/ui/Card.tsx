import type { ComponentProps } from 'react'

import styles from './Card.module.css'

/** A framed panel. Children are separated by lines, as in the lists of the design. */
export function Card({ className = '', ...props }: ComponentProps<'div'>) {
  return <div className={`${styles.card} ${className}`} {...props} />
}
