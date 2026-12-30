import { Check, RefreshCw, Trash2 } from 'lucide-react'
import { useRef, useState } from 'react'

import { Button } from '@/shared/ui/Button'

import { inDays } from '../days'
import { useInView, useReducedMotion } from '../hooks/motion'
import { vars } from '../vars'
import styles from './featureDemos.module.css'
import shared from './shared.module.css'

/** Some demos play once, when they are on screen. */
function useArrived() {
  const ref = useRef<HTMLDivElement>(null)
  const arrived = useInView(ref, 0.6, true)
  return { ref, arrived }
}

function Tick({ on }: { on: boolean }) {
  return (
    <span className={`${styles.tick} ${on ? styles.on : ''}`}>
      <svg width="11" height="11" viewBox="0 0 12 12" aria-hidden="true">
        <path d="M2 6.5L4.8 9.2L10 3.2" pathLength="1" />
      </svg>
    </span>
  )
}

// --- Ask your PDFs -----------------------------------------------------------
const LINE_WIDTHS = [96, 100, 74, 90, 100, 58, 82, 94]
/** The lines that answer the question, on each page. */
const PAGES: Record<number, number[]> = { 2: [0, 1], 4: [3, 4, 5], 5: [1, 2], 8: [6, 7] }

export function PdfDemo() {
  const { ref, arrived } = useArrived()
  const [page, setPage] = useState(5)
  return (
    <div ref={ref} className={styles.pdf}>
      <div aria-hidden="true" className={styles.papers}>
        {[styles.paperLeft, styles.paperRight, styles.paper].map((className, paper) => (
          <div key={className} className={className}>
            <div className={shared.titleLine} style={vars({ '--w': '56%' })} />
            {LINE_WIDTHS.slice(0, paper === 2 ? 8 : 4).map((width, i) => (
              <div
                key={i}
                className={`${shared.line} ${styles.answer} ${
                  paper === 2 && PAGES[page]?.includes(i) ? styles.marked : ''
                }`}
                style={vars({ '--w': `${width}%` })}
              />
            ))}
            {paper === 2 && arrived && <div className={styles.scan} />}
          </div>
        ))}
      </div>
      <div role="group" aria-label="Pages" className={styles.pages}>
        {Object.keys(PAGES).map(Number).map((number) => (
          <button
            key={number}
            type="button"
            aria-pressed={number === page}
            onClick={() => setPage(number)}
          >
            p. {number}
          </button>
        ))}
      </div>
    </div>
  )
}

// --- Tasks from a sentence ---------------------------------------------------
export function TasksDemo() {
  const [done, setDone] = useState([true, true, false])
  return (
    <div className={`${shared.sheet} ${styles.sheet}`}>
      {['Set up virtual environment', 'Install required libraries', 'Write unit tests'].map(
        (title, i) => (
          <button
            key={title}
            type="button"
            role="checkbox"
            aria-checked={done[i]}
            className={`${shared.row} ${styles.task}`}
            onClick={() => setDone(done.map((value, index) => (index === i ? !value : value)))}
          >
            <Tick on={done[i] ?? false} />
            <span className={styles.taskTitle}>{title}</span>
          </button>
        ),
      )}
    </div>
  )
}

// --- Search by meaning -------------------------------------------------------
const SEARCHES = [
  ['how long do refunds take', 'Refund policy questions', 'To settle before the policy is final'],
  ['what python version did we pick', 'Python project setup', 'Use 3.12 and pin versions'],
  ['who was going to call the client', 'Team meeting, follow-ups', 'Sara rings them on Thursday'],
] as const

export function SearchDemo() {
  const [index, setIndex] = useState(0)
  const [question, title, text] = SEARCHES[index % SEARCHES.length] ?? SEARCHES[0]
  return (
    <div className={styles.search}>
      <button type="button" className={styles.searchBox} onClick={() => setIndex(index + 1)}>
        <span>{question}</span>
        <RefreshCw size={15} aria-hidden="true" />
        <span className={shared.srOnly}>Try another search</span>
      </button>
      <span aria-hidden="true" className={styles.link} />
      <div key={index} role="status" className={`${styles.found} ${index > 0 ? shared.rise : ''}`}>
        <p>{title}</p>
        <p>{text}</p>
      </div>
    </div>
  )
}

// --- Switch models -----------------------------------------------------------
const MODELS = [
  ['GPT-OSS 120B', 'Careful answers', 'Groq'],
  ['GPT-OSS 20B', 'Quick replies', 'Groq'],
  ['Gemini 3.5 Flash-Lite', 'Long chats', 'Gemini'],
  ['Gemini 3.1 Flash-Lite', 'A second opinion', 'Gemini'],
] as const

export function ModelsDemo() {
  const [selected, setSelected] = useState(1)
  return (
    <div role="group" aria-label="Models" className={`${shared.sheet} ${styles.models}`}>
      <span
        aria-hidden="true"
        className={styles.selection}
        style={vars({ '--selected': selected })}
      />
      {MODELS.map(([name, use, service], i) => (
        <button
          key={name}
          type="button"
          aria-pressed={i === selected}
          className={styles.model}
          onClick={() => setSelected(i)}
        >
          <span>{name}</span>
          <span>{use}</span>
          <span className={shared.mono}>{service}</span>
        </button>
      ))}
    </div>
  )
}

// --- Scanned pages -----------------------------------------------------------
export function ScanDemo() {
  const { ref, arrived } = useArrived()
  const [runs, setRuns] = useState(0)
  return (
    <div ref={ref} className={styles.scanned}>
      <button
        type="button"
        aria-label="Read the scanned page again"
        className={styles.scanPaper}
        onClick={() => setRuns(runs + 1)}
      >
        <span key={runs} className={arrived ? styles.reading : styles.unread}>
          <span className={styles.photo}>
            <span>Invoice 2041</span>
            <span>Delivered on 3 March</span>
            <span>Total: 480.00</span>
          </span>
          <span aria-hidden="true" className={styles.clear}>
            <span>Invoice 2041</span>
            <span>Delivered on 3 March</span>
            <span>Total: 480.00</span>
          </span>
          <span className={styles.beam} />
        </span>
      </button>
    </div>
  )
}

// --- Change many at once -----------------------------------------------------
export function BulkDemo() {
  const [moved, setMoved] = useState(false)
  return (
    <div className={styles.bulk}>
      <button
        type="button"
        aria-pressed={moved}
        className={styles.say}
        onClick={() => setMoved(!moved)}
      >
        {moved ? 'Undo that' : 'Move them all to next week'}
      </button>
      <div className={`${shared.sheet} ${styles.sheet}`}>
        {['Call the bank', 'Book the room', 'Send the slides'].map((title, i) => (
          <p key={title} className={shared.row}>
            <span>{title}</span>
            <span
              key={`${moved}`}
              className={`${shared.mono} ${shared.rise}`}
              style={vars({ '--i': i, '--gap': '0.11s' })}
            >
              {inDays(i + (moved ? 7 : 0))}
            </span>
          </p>
        ))}
      </div>
    </div>
  )
}

// --- Deleting asks first -----------------------------------------------------
export function ConfirmDemo() {
  const [answer, setAnswer] = useState<'kept' | 'deleted' | null>(null)
  return (
    <div role="status" className={styles.confirm}>
      {answer === null ? (
        <div className={`${shared.sheet} ${styles.question}`}>
          <p>Delete 3 old notes?</p>
          <div>
            <Button size="lg" onClick={() => setAnswer('kept')}>
              Keep
            </Button>
            <Button size="lg" onClick={() => setAnswer('deleted')}>
              <Trash2 size={15} aria-hidden="true" />
              Delete
            </Button>
          </div>
        </div>
      ) : (
        <button
          type="button"
          className={`${styles.quiet} ${shared.rise}`}
          onClick={() => setAnswer(null)}
        >
          <Check size={15} aria-hidden="true" />
          {answer === 'kept' ? 'All 3 notes kept.' : '3 notes deleted, because you said so.'} Ask again?
        </button>
      )}
    </div>
  )
}

// --- Memories ----------------------------------------------------------------
export function MemoryDemo() {
  const [saved, setSaved] = useState(true)
  return (
    <div className={styles.memory}>
      <p className={`${styles.bubble} ${saved ? '' : styles.forgotten}`}>
        Remember that I prefer short answers
      </p>
      <button
        key={`${saved}`}
        type="button"
        className={`${styles.quiet} ${shared.rise}`}
        onClick={() => setSaved(!saved)}
      >
        {saved && <Check size={15} aria-hidden="true" />}
        {saved ? 'Saved. Forget it?' : 'Forgotten. Bring it back?'}
      </button>
    </div>
  )
}

// --- Light and dark ----------------------------------------------------------
export function ThemeDemo() {
  const { ref, arrived } = useArrived()
  const reduced = useReducedMotion()
  const [split, setSplit] = useState<number | null>(null)
  const place = split ?? (arrived || reduced ? 50 : 100)
  return (
    <div
      ref={ref}
      className={`${styles.themes} ${split === null ? styles.wiping : ''}`}
      style={vars({ '--split': `${place}%` })}
    >
      {['', styles.light].map((className) => (
        <div key={className} aria-hidden="true" className={`${styles.app} ${className}`}>
          <div>
            <span />
            <span />
            <span />
          </div>
          <div>
            <span />
            <span />
            <span />
            <span />
          </div>
        </div>
      ))}
      <span aria-hidden="true" className={styles.divider} />
      {/* A real slider on top, so it also works with a finger and with the arrow keys */}
      <input
        type="range"
        min={0}
        max={100}
        value={place}
        aria-label="Compare the dark and the light theme"
        onChange={(event) => setSplit(event.target.valueAsNumber)}
      />
    </div>
  )
}
