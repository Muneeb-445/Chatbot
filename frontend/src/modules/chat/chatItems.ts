import type { AnswerExtras, Citation, Message, Run } from './types'

/** One question or answer on the page. */
export type ChatItem = AnswerExtras & {
  role: 'user' | 'assistant'
  text: string
  /** Set for answers of this visit. */
  run?: Run
  /** It is on the server, or will be. */
  saved: boolean
}

const NO_EXTRAS: AnswerExtras = { citations: [], tasks: [], confirmations: [] }

/**
 * Put the questions of this visit between the saved messages. The server saves a question at
 * once but its answer only at the end, and never the text of an answer that was stopped.
 */
export function buildItems(messages: Message[], runs: Run[]): ChatItem[] {
  const before: ChatItem[][] = Array.from({ length: messages.length + 1 }, () => [])
  const runOfAnswer = new Map<number, Run>()

  for (const run of runs) {
    const question = findQuestion(messages, run)
    const answer: ChatItem = {
      role: 'assistant',
      text: run.text,
      citations: run.citations,
      tasks: run.tasks,
      confirmations: run.confirmations,
      run,
      saved: run.status === 'done' && run.text.trim() !== '',
    }
    if (question === -1) {
      before[Math.min(run.position, messages.length)]?.push(
        {
          ...NO_EXTRAS,
          role: 'user',
          text: run.question,
          saved: run.sent || run.status === 'running',
        },
        answer,
      )
    } else if (!isAnswer(messages[question + 1])) {
      before[question + 1]?.push(answer)
    } else if (run.status === 'done') {
      runOfAnswer.set(question + 1, run)
    }
  }

  return before.flatMap((items, i) => {
    const message = messages[i]
    return message ? [...items, savedItem(message, runOfAnswer.get(i))] : items
  })
}

/** The server has an answer to the question of this run. */
export function hasSavedAnswer(messages: Message[], run: Run) {
  const question = findQuestion(messages, run)
  return question !== -1 && isAnswer(messages[question + 1])
}

function findQuestion(messages: Message[], { position, question }: Run) {
  return messages.findIndex(
    (message, i) => i >= position && message.role === 'user' && message.content === question,
  )
}

const isAnswer = (message: Message | undefined) => message?.role === 'assistant'

function savedItem(message: Message, run: Run | undefined): ChatItem {
  if (!isAnswer(message)) {
    return { ...NO_EXTRAS, role: 'user', text: message.content, saved: true }
  }
  const extras = readExtras(message.metadata_json)
  // Tasks of an earlier try, before the connection broke, are only known here
  const tasks = run && run.tasks.length > extras.tasks.length ? run.tasks : extras.tasks
  return { ...extras, tasks, role: 'assistant', text: message.content, run, saved: true }
}

function readExtras(metadata = '{}'): AnswerExtras {
  try {
    const extras = JSON.parse(metadata) as Partial<AnswerExtras>
    const list = <T>(value: T[] | undefined) => (Array.isArray(value) ? value : [])
    return {
      citations: list(extras.citations),
      tasks: list(extras.tasks),
      confirmations: list(extras.confirmations),
    }
  } catch {
    return NO_EXTRAS
  }
}

/** The pages of each file in order, such as "p. 2, 4, 5". */
export function groupByFile(citations: Citation[]) {
  const files = new Map<string, Set<number>>()
  for (const { filename, page } of citations) {
    files.set(filename, (files.get(filename) ?? new Set()).add(page))
  }
  return [...files].map(([filename, pages]) => ({
    filename,
    pages: `p. ${[...pages].sort((a, b) => a - b).join(', ')}`,
  }))
}
