import { useRef } from 'react'

import { useReducedMotion, useScrollProgress } from '../hooks/motion'
import styles from './Requests.module.css'

const TOP = [
  'What does page 5 say about refunds?',
  'Put “call the bank” on my list',
  'Find that note about the README',
  'Summarise this PDF',
  'What’s left for today?',
  'Move everything to Monday',
]
const BOTTOM = [
  'What did I decide last week?',
  'Remember I prefer short answers',
  'Compare these two documents',
  'Move that to Friday',
  'Write a note about the meeting',
  'Make this into five tasks',
]
const DISTANCE = 420

/** Two rows of examples that slide in opposite directions, only while the visitor scrolls. */
export function Requests() {
  const section = useRef<HTMLElement>(null)
  const top = useRef<HTMLDivElement>(null)
  const bottom = useRef<HTMLDivElement>(null)

  useScrollProgress(section, !useReducedMotion(), (progress) => {
    top.current?.style.setProperty('--x', `${-progress * DISTANCE}px`)
    bottom.current?.style.setProperty('--x', `${progress * DISTANCE - DISTANCE}px`)
  })

  return (
    <section ref={section} aria-label="Things you can ask" className={styles.requests}>
      {[
        { ref: top, texts: TOP },
        { ref: bottom, texts: BOTTOM },
      ].map(({ ref, texts }, index) => (
        <div key={index} ref={ref} className={styles.row}>
          {/* The copies fill wide screens */}
          {[0, 1, 2].map((copy) => (
            <ul key={copy} aria-hidden={copy > 0} className={styles.list}>
              {texts.map((text) => (
                <li key={text}>{text}</li>
              ))}
            </ul>
          ))}
        </div>
      ))}
    </section>
  )
}
