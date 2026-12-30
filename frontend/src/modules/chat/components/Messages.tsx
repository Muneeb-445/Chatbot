import { Banner } from '@/shared/ui/Banner'
import { Logo } from '@/shared/ui/Logo'
import { Skeleton } from '@/shared/ui/Skeleton'

import { groupByFile, type ChatItem } from '../chatItems'
import { useChatStore } from '../hooks/chatContext'
import type { Citation, Run } from '../types'
import { ConfirmCard } from './ConfirmCard'
import { Markdown } from './Markdown'
import styles from './Messages.module.css'
import { TaskCard } from './TaskCard'

export function UserMessage({ text }: { text: string }) {
  return (
    <article aria-label="You" className={styles.user}>
      {text}
    </article>
  )
}

type AssistantMessageProps = {
  item: ChatItem
  /** Only the last question of a chat can be tried again. */
  isLast: boolean
}

export function AssistantMessage({ item, isLast }: AssistantMessageProps) {
  const { text, citations, tasks, confirmations, run } = item
  const store = useChatStore()
  const isRunning = run?.status === 'running'
  const problem = run?.failure && (
    <NoReply run={run} onRetry={isLast ? () => store.retry(run.id) : undefined} />
  )
  if (problem && !text && tasks.length === 0 && confirmations.length === 0) return problem

  return (
    <article aria-label="Assistant" aria-busy={isRunning} className={styles.assistant}>
      <Logo size={28} />
      <div className={styles.answer}>
        {text && <Markdown text={text} />}
        {isRunning && (
          <p role="status" className={styles.step}>
            {run.step}
          </p>
        )}
        {isRunning && !text && <AnswerLoading />}
        {run?.status === 'stopped' && <p className={styles.step}>Stopped</p>}
        {run?.status === 'done' && !text && <p className={styles.step}>Done</p>}
        {tasks.length > 0 && <TaskCard tasks={tasks} isRunning={isRunning} />}
        {confirmations.map((confirmation, i) => (
          <ConfirmCard
            key={i}
            confirmation={confirmation}
            result={run?.decisions[i]}
            onDecide={run && ((result) => store.decide(run.id, i, result))}
          />
        ))}
        {problem}
        {citations.length > 0 && <Citations citations={citations} />}
      </div>
    </article>
  )
}

function NoReply({ run, onRetry }: { run: Run; onRetry: (() => void) | undefined }) {
  const { kind, reason } = run.failure ?? {}
  const changedNothing = !run.uncertain && run.tasks.length === 0

  if (kind === 'refused') {
    return (
      <Banner title="Your message was not sent" onRetry={onRetry}>
        {reason}
      </Banner>
    )
  }
  return (
    <Banner
      title={run.text ? 'The reply is not complete' : 'No reply came back'}
      onRetry={onRetry}
    >
      {kind === 'connection'
        ? 'The connection was lost. Some changes may already be saved.'
        : `Your message is saved${changedNothing ? ' and no tasks were created' : ''}. ${run.usedUp ? '' : reason}`}
    </Banner>
  )
}

function Citations({ citations }: { citations: Citation[] }) {
  return (
    <ul aria-label="Sources" className={styles.sources}>
      {groupByFile(citations).map(({ filename, pages }) => (
        <li key={filename}>
          {filename} <span className={styles.pages}>{pages}</span>
        </li>
      ))}
    </ul>
  )
}

function AnswerLoading() {
  return (
    <div className={styles.loading}>
      <Skeleton width="92%" />
      <Skeleton width="84%" />
      <Skeleton width="46%" />
    </div>
  )
}

/** While a saved chat is loaded. */
export function MessagesLoading() {
  return (
    <>
      <div className={styles.user}>
        <Skeleton width={180} height={20} />
      </div>
      <div className={styles.assistant}>
        <Logo size={28} />
        <div className={styles.answer}>
          <AnswerLoading />
        </div>
      </div>
    </>
  )
}
