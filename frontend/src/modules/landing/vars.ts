import type { CSSProperties } from 'react'

/** CSS variables for one element, such as vars({ '--i': 2 }). */
export const vars = (values: Record<`--${string}`, string | number>) => values as CSSProperties
