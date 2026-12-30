import { useRef, useState } from 'react'

import { Button } from '@/shared/ui/Button'
import { Logo } from '@/shared/ui/Logo'

import { GOALS, type StepResult } from '../agentGoals'
import { useInView, useReducedMotion, useTimer } from '../hooks/motion'
import { vars } from '../vars'
import styles from './Agent.module.css'
import shared from './shared.module.css'

const WORK_MS = 800
const SHOW_MS = 1900

type Mode = 'waiting' | 'running' | 'paused' | 'finished'
type Run = { goal: number; step: number; ready: boolean; mode: Mode }

function newRun(goal: number, finished: boolean): Run {
  if (!finished) return { goal, step: 0, ready: false, mode: 'running' }
  return { goal, step: (GOALS[goal]?.steps.length ?? 1) - 1, ready: true, mode: 'finished' }
}

/** The assistant works through a goal, step by step. It starts once, when it is on screen. */
export function Agent() {
  const reduced = useReducedMotion()
  const ref = useRef<HTMLDivElement>(null)
  const seen = useInView(ref, 0.45, true)
  const inView = useInView(ref)
  const [run, setRun] = useState<Run>({ goal: 0, step: 0, ready: false, mode: 'waiting' })

  const begin = (goal: number) => setRun(newRun(goal, reduced))
  if (run.mode === 'waiting' && (seen || reduced)) begin(0)

  const { goal, step, ready, mode } = run
  const steps = GOALS[goal]?.steps ?? []
  const current = steps[step]

  useTimer(
    `${goal} ${step} ${ready}`,
    ready ? SHOW_MS : WORK_MS,
    mode === 'running' && inView,
    () => {
      if (ready) setRun({ ...run, step: step + 1, ready: false })
      else setRun({ ...run, ready: true, mode: step === steps.length - 1 ? 'finished' : mode })
    },
  )

  if (!current) return null
  const started = mode !== 'waiting'
  const made = steps.slice(0, ready ? step + 1 : step).flatMap((s) => s.made ?? [])

  return (
    <div ref={ref} className={styles.panel}>
      <div role="group" aria-label="Choose a goal" className={styles.goals}>
        {GOALS.map(({ title }, index) => (
          <button
            key={title}
            type="button"
            aria-pressed={index === goal}
            className={styles.goal}
            onClick={() => begin(index)}
          >
            {title}
          </button>
        ))}
      </div>

      <div className={styles.body}>
        <div className={styles.track}>
          <ol className={styles.steps}>
            {steps.map(({ title, summary }, index) => {
              const isCurrent = started && index === step
              const done = index < step || (isCurrent && ready)
              const state = done ? summary : isCurrent ? 'Working on it' : 'Up next'
              return (
                <li key={title}>
                  <button
                    type="button"
                    aria-current={isCurrent ? 'step' : undefined}
                    className={`${styles.step} ${done || isCurrent ? styles.reached : ''}`}
                    onClick={() => setRun({ goal, step: index, ready: true, mode: 'paused' })}
                  >
                    <span className={styles.dot} />
                    <span className={styles.stepTitle}>{title}</span>
                    <span className={styles.state}>{state}</span>
                  </button>
                </li>
              )
            })}
          </ol>
          <div
            aria-hidden="true"
            className={styles.path}
            style={vars({ '--step': step, '--done': step / (steps.length - 1) })}
          >
            <div className={styles.fill} style={vars({ '--count': steps.length - 1 })} />
            <div className={styles.walker}>
              <Logo size={34} alive />
            </div>
          </div>
        </div>

        <div className={styles.work}>
          <p className={styles.place}>
            <span>{current.place}</span>
            <span className={shared.mono}>{`Step ${step + 1} of ${steps.length}`}</span>
          </p>
          <div key={`${goal} ${step} ${ready}`} className={styles.desk}>
            {ready ? (
              <Result result={current.result} />
            ) : (
              started && (
                <div className={`${shared.waiting} ${styles.waiting}`}>
                  <span />
                  <span />
                </div>
              )
            )}
          </div>
        </div>
      </div>

      <div className={styles.bottom}>
        <ul aria-label="Made so far" className={styles.made}>
          {made.map((text) => (
            <li key={`${goal} ${text}`} className={shared.rise}>
              {text}
            </li>
          ))}
          {made.length === 0 && <li className={styles.nothing}>What it makes will collect here</li>}
        </ul>
        <Button
          size="lg"
          onClick={() =>
            mode === 'running'
              ? setRun({ ...run, mode: 'paused' })
              : mode === 'paused'
                ? setRun({ ...run, mode: step === steps.length - 1 ? 'finished' : 'running' })
                : begin(goal)
          }
        >
          {{ waiting: 'Start', running: 'Pause', paused: 'Continue', finished: 'Run it again' }[mode]}
        </Button>
      </div>
    </div>
  )
}

function Result({ result }: { result: StepResult }) {
  switch (result.kind) {
    case 'plan':
      return (
        <ol className={`${shared.sheet} ${styles.list}`}>
          {result.rows.map((text, i) => (
            <li key={text} className={shared.row}>
              <span className={shared.mono}>{i + 1}</span>
              <span className={shared.rise} style={vars({ '--i': i, '--gap': '0.16s' })}>
                {text}
              </span>
            </li>
          ))}
        </ol>
      )
    case 'tasks':
      return (
        <ul className={`${shared.sheet} ${styles.list}`}>
          {result.rows.map(({ title, date }, i) => (
            <li
              key={title}
              className={`${shared.row} ${shared.rise}`}
              style={vars({ '--i': i, '--gap': '0.16s' })}
            >
              <span className={shared.box} />
              <span>{title}</span>
              <span className={shared.mono}>{date}</span>
            </li>
          ))}
        </ul>
      )
    case 'search':
      return (
        <ul className={styles.found}>
          {result.items.map(({ title, tag }, i) => (
            <li
              key={title}
              className={`${styles.match} ${shared.rise}`}
              style={vars({ '--i': i, '--gap': '0.12s' })}
            >
              <span>{title}</span>
              <span>{tag}</span>
            </li>
          ))}
        </ul>
      )
    case 'read':
      return (
        <div className={`${shared.sheet} ${styles.page}`}>
          <p className={styles.fileName}>
            <span>{result.file}</span>
            <span className={shared.mono}>{result.pages}</span>
          </p>
          <div className={shared.titleLine} style={vars({ '--w': '40%' })} />
          <div className={shared.line} style={vars({ '--w': '94%' })} />
          <div className={shared.line} style={vars({ '--w': '80%' })} />
          {result.lines.map((text, i) => (
            <p key={text} className={styles.mark} style={vars({ '--i': i })}>
              {text}
            </p>
          ))}
          <div className={shared.line} style={vars({ '--w': '90%' })} />
          <div className={shared.line} style={vars({ '--w': '98%' })} />
          <div className={shared.line} style={vars({ '--w': '52%' })} />
          <div className={styles.scan} />
        </div>
      )
    case 'note':
      return (
        <div className={`${shared.sheet} ${styles.note}`}>
          {[result.title, ...result.lines].map((text, i) => (
            <p key={text} className={styles.written} style={vars({ '--i': i })}>
              {text}
            </p>
          ))}
        </div>
      )
    case 'reply':
      return (
        <div className={`${styles.message} ${shared.rise}`}>
          <Logo size={40} />
          <p>{result.text}</p>
        </div>
      )
  }
}
