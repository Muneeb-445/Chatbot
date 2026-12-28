import { FileText, Search, SquareCheck } from 'lucide-react'

import { Logo } from '@/shared/ui/Logo'

import styles from './NewChat.module.css'

// The user completes the sentence, so a click must not send it yet
const IDEAS = [
  {
    icon: FileText,
    title: 'Read this for me',
    text: 'Summarise a document I uploaded',
    start: 'Summarise my document ',
  },
  {
    icon: SquareCheck,
    title: 'Plan my week',
    text: 'Turn it into a list of tasks',
    start: 'Create tasks for my week: ',
  },
  {
    icon: Search,
    title: 'Where did I write that?',
    text: 'Find a note by what it was about',
    start: 'Search my notes for ',
  },
]

/** The greeting of an empty chat. */
export function NewChat({ onChoose }: { onChoose: (start: string) => void }) {
  return (
    <div className={styles.scroll}>
      <div className={styles.content}>
        <Logo size={56} />
        <h2 className={styles.title}>What can I take off your plate?</h2>
        <p className={styles.text}>
          Ask a question, hand over a list, or find something you half remember.
        </p>
        <div className={styles.ideas}>
          {IDEAS.map(({ icon: Icon, title, text, start }) => (
            <button
              key={title}
              type="button"
              onClick={() => onChoose(start)}
              className={styles.idea}
            >
              <Icon size={16} aria-hidden="true" className={styles.icon} />
              <span className={styles.name}>{title}</span>
              <span className={styles.what}>{text}</span>
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}
