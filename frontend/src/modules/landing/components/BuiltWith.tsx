import { useState } from 'react'

import styles from './BuiltWith.module.css'
import { Reveal } from './Reveal'

/** [kind, sign, name, what it does here] */
const TECHNOLOGIES = [
  ['AI service', 'Gq', 'Groq API', 'Runs the GPT-OSS models and streams their replies word by word.'],
  ['AI service', 'Ge', 'Gemini API', 'A second service with its own limits, so a chat can always go on.'],
  ['Model', '120', 'GPT-OSS 120B', 'For careful answers and long documents.'],
  ['Model', '20', 'GPT-OSS 20B', 'For quick replies to everyday questions.'],
  ['Models', '3.x', 'Gemini Flash-Lite', 'Versions 3.5 and 3.1, for long chats and a second opinion.'],
  ['Search', '≈', 'pgvector', 'Finds notes and pages by meaning, inside the same database.'],
  ['Scans', 'Aa', 'RapidOCR', 'Reads the text in scanned pages, without sending them away.'],
  ['Limits', 'Rd', 'Redis', 'Counts requests, so nobody can overload the assistant.'],
  ['Interface', 'Re', 'React', 'Everything you see and click, on a desk and on a phone.'],
  ['Language', 'Ts', 'TypeScript', 'Finds mistakes in the interface before they reach you.'],
  ['Server', 'Fa', 'FastAPI', 'The Python server that connects the chat, your data and the models.'],
  ['Storage', 'Pg', 'PostgreSQL', 'Keeps chats, tasks, notes and documents, separate for every user.'],
] as const

/** Cards that turn over. Only one is open at a time. */
export function BuiltWith() {
  const [open, setOpen] = useState<string | null>(null)
  return (
    <div className={styles.grid}>
      {TECHNOLOGIES.map(([kind, sign, name, job], i) => {
        const isOpen = name === open
        return (
          <Reveal key={name} kind="turn" delay={(i % 4) * 0.07}>
            <button
              type="button"
              aria-expanded={isOpen}
              aria-label={isOpen ? `${name}: ${job}` : `${name}, ${kind}`}
              className={styles.card}
              onClick={() => setOpen(isOpen ? null : name)}
            >
              <span className={styles.inner}>
                <span className={styles.front}>
                  <span className={styles.kind}>{kind}</span>
                  <span aria-hidden="true" className={styles.sign}>
                    {sign}
                  </span>
                  <span className={styles.name}>{name}</span>
                </span>
                <span aria-hidden={!isOpen} className={styles.back}>
                  <span aria-hidden="true" className={styles.backName}>
                    {name}
                  </span>
                  <span>{job}</span>
                </span>
              </span>
            </button>
          </Reveal>
        )
      })}
    </div>
  )
}
