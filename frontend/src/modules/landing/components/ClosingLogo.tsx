import { useEffect, useRef, useState } from 'react'

import { Logo } from '@/shared/ui/Logo'

import { useInView, useReducedMotion } from '../hooks/motion'
import { vars } from '../vars'
import styles from './ClosingLogo.module.css'

const SIZE = 184
const LOOK_PIXELS = 5

/** The eyes follow the mouse, and a click makes it hop. */
export function ClosingLogo() {
  const ref = useRef<HTMLButtonElement>(null)
  const inView = useInView(ref)
  const reduced = useReducedMotion()
  const [hops, setHops] = useState(0)

  useEffect(() => {
    if (!inView || reduced) return
    const look = (event: globalThis.PointerEvent) => {
      if (!ref.current || event.pointerType !== 'mouse') return
      const { left, top, width, height } = ref.current.getBoundingClientRect()
      const x = event.clientX - left - width / 2
      const y = event.clientY - top - height / 2
      const distance = Math.hypot(x, y) || 1
      const reach = LOOK_PIXELS * Math.min(1, distance / 200)
      ref.current.style.setProperty('--look-x', `${(x / distance) * reach}px`)
      ref.current.style.setProperty('--look-y', `${(y / distance) * reach}px`)
    }
    window.addEventListener('pointermove', look, { passive: true })
    return () => window.removeEventListener('pointermove', look)
  }, [inView, reduced])

  return (
    <button
      ref={ref}
      type="button"
      aria-label="Say hello to the assistant"
      className={styles.button}
      onClick={() => setHops(hops + 1)}
    >
      <span
        key={hops}
        className={hops > 0 ? styles.hop : styles.still}
        style={vars({ '--lean': hops % 2 ? '7deg' : '-7deg' })}
      >
        <Logo size={SIZE} alive />
      </span>
    </button>
  )
}
