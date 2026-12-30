import { useRef, useState } from 'react'

import { useReducedMotion, useScrollProgress } from '../hooks/motion'
import styles from './Statement.module.css'

const WORDS =
  'You say it in your own words. It finds the page, writes the note and makes the list. And it always asks before it deletes anything.'.split(
    ' ',
  )

/** A sentence that lights up word by word while the visitor scrolls. */
export function Statement() {
  const ref = useRef<HTMLParagraphElement>(null)
  const reduced = useReducedMotion()
  const [lit, setLit] = useState(0)

  // Complete when the sentence is a little above the middle of the screen
  useScrollProgress(ref, !reduced, (progress) =>
    setLit(Math.round(((progress - 0.15) / 0.45) * WORDS.length)),
  )

  return (
    <section aria-label="In short" className={styles.section}>
      <p ref={ref} className={styles.text}>
        {WORDS.map((word, i) => (
          <span key={i} className={reduced || i < lit ? styles.lit : styles.word}>
            {word}{' '}
          </span>
        ))}
      </p>
    </section>
  )
}
