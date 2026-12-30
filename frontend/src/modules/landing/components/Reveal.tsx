import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react'

import { useReducedMotion } from '../hooks/motion'
import { vars } from '../vars'
import styles from './Reveal.module.css'

type RevealProps = {
  children: ReactNode
  className?: string
  /** slide: comes up from below. turn: turns into place like a card. */
  kind?: 'slide' | 'turn'
  /** Seconds after the first one of a row. */
  delay?: number
}

/**
 * Lets something appear when it is scrolled into view, once. It is only hidden while it is below
 * the screen, so nothing disappears that a visitor can already see.
 */
export function Reveal({ children, className = '', kind = 'slide', delay = 0 }: RevealProps) {
  const ref = useRef<HTMLDivElement>(null)
  const [hidden, setHidden] = useState(false)
  const reduced = useReducedMotion()

  useLayoutEffect(() => {
    if (typeof IntersectionObserver === 'undefined' || !ref.current) return
    setHidden(ref.current.getBoundingClientRect().top > window.innerHeight)
  }, [])

  useEffect(() => {
    if (!hidden || !ref.current) return
    const observer = new IntersectionObserver(
      (entries) => entries.some((entry) => entry.isIntersecting) && setHidden(false),
      // Everything above the screen counts as seen, also after a jump to the end of the page
      { threshold: 0.15, rootMargin: '1000000px 0px 0px 0px' },
    )
    observer.observe(ref.current)
    return () => observer.disconnect()
  }, [hidden])

  return (
    <div
      ref={ref}
      className={`${styles.reveal} ${hidden && !reduced ? styles[kind] : ''} ${className}`}
      style={vars({ '--delay': `${delay}s` })}
    >
      {children}
    </div>
  )
}
