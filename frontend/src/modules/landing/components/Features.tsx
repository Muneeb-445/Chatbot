import type { ReactNode } from 'react'

import {
  BulkDemo,
  ConfirmDemo,
  MemoryDemo,
  ModelsDemo,
  PdfDemo,
  ScanDemo,
  SearchDemo,
  TasksDemo,
  ThemeDemo,
} from './featureDemos'
import styles from './Features.module.css'
import { Reveal } from './Reveal'
import { TiltCard } from './TiltCard'

type Feature = { title: string; text: string; width: 4 | 5 | 6 | 7; demo: ReactNode }

const FEATURES: Feature[] = [
  {
    title: 'Ask your PDFs',
    text: 'Upload a document and question it. Answers show the pages they came from, so you can check.',
    width: 7,
    demo: <PdfDemo />,
  },
  {
    title: 'Tasks from a sentence',
    text: 'Say what’s ahead and get a list you can date, edit and tick off.',
    width: 5,
    demo: <TasksDemo />,
  },
  {
    title: 'Search by meaning',
    text: 'Describe the note you’re after. The words don’t have to match.',
    width: 5,
    demo: <SearchDemo />,
  },
  {
    title: 'Switch models in a click',
    text: 'Pick the model that suits the question. When one reaches its daily limit, another can take over in the same chat.',
    width: 7,
    demo: <ModelsDemo />,
  },
  {
    title: 'Scans count too',
    text: 'It reads the text in scanned pages, not only in digital ones.',
    width: 4,
    demo: <ScanDemo />,
  },
  {
    title: 'Change many at once',
    text: 'Move, edit or finish a whole list with one sentence.',
    width: 4,
    demo: <BulkDemo />,
  },
  {
    title: 'You have the last word',
    text: 'The assistant can’t delete notes or tasks by itself. It always asks you first.',
    width: 4,
    demo: <ConfirmDemo />,
  },
  {
    title: 'It remembers what you tell it',
    text: 'Preferences carry over between chats. See them all in Settings and forget any of them.',
    width: 6,
    demo: <MemoryDemo />,
  },
  {
    title: 'Light, dark, desk or pocket',
    text: 'Follows your device’s theme and fits a phone as well as a wide screen.',
    width: 6,
    demo: <ThemeDemo />,
  },
]

export function Features() {
  return (
    <div className={styles.grid}>
      {FEATURES.map(({ title, text, width, demo }) => (
        <Reveal key={title} className={styles[`width${width}`]}>
          <TiltCard>
            <div className={styles.demo}>{demo}</div>
            <div className={styles.text}>
              <h3>{title}</h3>
              <p>{text}</p>
            </div>
          </TiltCard>
        </Reveal>
      ))}
    </div>
  )
}
