import { useRef, type PointerEvent, type ReactNode } from 'react'

import { useReducedMotion } from '../hooks/motion'
import styles from './TiltCard.module.css'

const MAX_DEGREES = 2.5

/** A card that leans towards the mouse, and settles back when it leaves. */
export function TiltCard({ children }: { children: ReactNode }) {
  const ref = useRef<HTMLElement>(null)
  const reduced = useReducedMotion()

  const lean = (x: number, y: number) => {
    ref.current?.style.setProperty('--turn-x', `${-y * 2 * MAX_DEGREES}deg`)
    ref.current?.style.setProperty('--turn-y', `${x * 2 * MAX_DEGREES}deg`)
  }
  const follow = (event: PointerEvent) => {
    if (reduced || event.pointerType !== 'mouse' || !ref.current) return
    const { left, top, width, height } = ref.current.getBoundingClientRect()
    lean((event.clientX - left) / width - 0.5, (event.clientY - top) / height - 0.5)
  }

  return (
    <article ref={ref} className={styles.card} onPointerMove={follow} onPointerLeave={() => lean(0, 0)}>
      {children}
    </article>
  )
}
