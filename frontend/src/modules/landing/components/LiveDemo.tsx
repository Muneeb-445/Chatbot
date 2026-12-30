import { Pause, Play } from 'lucide-react'
import { useRef, useState } from 'react'

import { Logo } from '@/shared/ui/Logo'

import { inDays } from '../days'
import { useInView, useReducedMotion, useTimer } from '../hooks/motion'
import { vars } from '../vars'
import styles from './LiveDemo.module.css'
import shared from './shared.module.css'

const NOTE_DAY = inDays(-6)

const DEMOS = [
  {
    tab: 'Read',
    question: 'What if a customer has lost the receipt?',
    answer: 'A manager needs to approve it. The rule is on page 5 of your policy manual.',
    source: 'Company_Policy_Manual.pdf p. 5',
    Result: PdfResult,
  },
  {
    tab: 'Plan',
    question: 'Create 4 tasks for me on Python development',
    answer: 'Done. Four tasks, starting with the setup so nothing blocks you later.',
    source: 'Added to Tasks',
    Result: TasksResult,
  },
  {
    tab: 'Recall',
    question: 'Where did I write about the README?',
    answer: `In a note from ${NOTE_DAY}. You wanted it to open with an example.`,
    source: 'Found in Notes',
    Result: NoteResult,
  },
] as const

const TYPE_MS = 50
const THINK_MS = 900
const HOLD_MS = 5200

type Phase = 'typing' | 'thinking' | 'done'

/** Three small films of the app. They play one after the other while they are on screen. */
export function LiveDemo() {
  const reduced = useReducedMotion()
  const ref = useRef<HTMLDivElement>(null)
  const inView = useInView(ref, 0.2)
  const [active, setActive] = useState(0)
  const [phase, setPhase] = useState<Phase>(reduced ? 'done' : 'typing')
  const [typed, setTyped] = useState(0)
  const [playing, setPlaying] = useState(!reduced)
  const running = playing && inView

  const demo = DEMOS[active] ?? DEMOS[0]
  const { question, answer, source, Result } = demo

  const open = (index: number) => {
    setActive(index)
    setTyped(0)
    setPhase(reduced ? 'done' : 'typing')
  }

  useTimer(
    `${active} ${phase} ${typed}`,
    { typing: TYPE_MS, thinking: THINK_MS, done: HOLD_MS }[phase],
    running,
    () => {
      if (phase === 'done') open((active + 1) % DEMOS.length)
      else if (phase === 'thinking') setPhase('done')
      else if (typed < question.length) setTyped(typed + 1)
      else setPhase('thinking')
    },
  )

  return (
    <section ref={ref} aria-label="Examples" className={styles.demo}>
      <div className={styles.bar}>
        {DEMOS.map(({ tab }, index) => (
          <button
            key={tab}
            type="button"
            aria-pressed={index === active}
            className={styles.tab}
            onClick={() => {
              open(index)
              if (!reduced) setPlaying(true)
            }}
          >
            {tab}
            {index === active && phase === 'done' && (
              <span
                className={styles.progress}
                style={vars({ '--state': running ? 'running' : 'paused' })}
              />
            )}
          </button>
        ))}
        <button
          type="button"
          aria-label={playing ? 'Pause the examples' : 'Play the examples'}
          className={styles.pause}
          onClick={() => setPlaying(!playing)}
        >
          {playing ? <Pause size={16} fill="currentColor" /> : <Play size={16} fill="currentColor" />}
        </button>
      </div>

      <p className={shared.srOnly}>{`Question: ${question} Answer: ${answer} ${source}.`}</p>
      <div aria-hidden="true" className={styles.stage}>
        <div className={styles.chat}>
          <p className={styles.question}>
            {phase === 'typing' ? question.slice(0, typed) : question}
            {phase === 'typing' && <span className={styles.cursor} />}
          </p>
          {phase !== 'typing' && (
            <div className={styles.reply}>
              <Logo size={28} />
              {phase === 'thinking' ? (
                <div className={`${shared.waiting} ${styles.thinking}`}>
                  <span />
                  <span />
                </div>
              ) : (
                <div className={shared.rise}>
                  <p>{answer}</p>
                  <p className={`${shared.mono} ${styles.source}`}>{source}</p>
                </div>
              )}
            </div>
          )}
        </div>
        <div className={styles.result}>
          {phase === 'done' ? <Result key={active} /> : <div className={styles.empty} />}
        </div>
      </div>
    </section>
  )
}

function PdfResult() {
  return (
    <div className={`${shared.sheet} ${shared.rise} ${styles.pdf}`}>
      <p className={styles.fileName}>
        <span>Company_Policy_Manual.pdf</span>
        <span className={shared.mono}>p. 5</span>
      </p>
      <div className={shared.titleLine} style={vars({ '--w': '46%' })} />
      {['96%', '100%', '72%'].map((width) => (
        <div key={width} className={shared.line} style={vars({ '--w': width })} />
      ))}
      <p className={styles.highlight}>Returns without a receipt need a manager’s approval.</p>
      {['100%', '92%', '97%', '40%'].map((width) => (
        <div key={width} className={shared.line} style={vars({ '--w': width })} />
      ))}
    </div>
  )
}

const TASKS = [
  ['Set up virtual environment', 0],
  ['Install required libraries', 2],
  ['Write unit tests', 3],
  ['Create documentation', 6],
] as const

function TasksResult() {
  return (
    <div className={`${shared.sheet} ${styles.tasks}`}>
      <p className={`${shared.row} ${styles.created}`}>4 tasks created</p>
      {TASKS.map(([title, days], i) => (
        <div key={title} className={shared.row}>
          <span className={shared.box} />
          <span className={shared.rise} style={vars({ '--i': i, '--gap': '0.11s' })}>
            {title}
          </span>
          <span className={shared.mono}>{inDays(days)}</span>
        </div>
      ))}
    </div>
  )
}

function NoteResult() {
  return (
    <div className={styles.notes}>
      <div className={styles.noteLeft} />
      <div className={styles.noteRight} />
      <div className={styles.note}>
        <p className={shared.mono}>{NOTE_DAY}</p>
        <p className={styles.noteTitle}>Ideas for the README</p>
        <p>Open with one example that runs.</p>
        <p>Put installation second and the full reference last.</p>
      </div>
    </div>
  )
}
