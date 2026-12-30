import type { Task } from '@/modules/tasks'
import type { components } from '@/shared/api/schema'

export type Conversation = components['schemas']['ConversationOut']
export type ConversationDetail = components['schemas']['ConversationDetailOut']
export type Message = components['schemas']['MessageOut']

/** A page of a PDF that the assistant has read for its answer. */
export type Citation = { filename: string; page: number }

/** A task that the assistant has created. */
export type CreatedTask = Omit<Task, 'created_at' | 'updated_at'>

/** The assistant never deletes anything itself: it asks the user first. */
export type Confirmation = {
  action: 'delete_task' | 'delete_tasks' | 'delete_notes'
  target_id?: number
  target_ids?: number[]
  title?: string
  /** For many notes only the first ones. */
  titles?: string[]
}

/** What an answer has besides its text. */
export type AnswerExtras = {
  citations: Citation[]
  tasks: CreatedTask[]
  confirmations: Confirmation[]
}

/** A question of this visit and its answer. Saved chats come from the server instead. */
export type Run = AnswerExtras & {
  id: number
  /** null while a new chat has no ID yet. */
  chatId: number | null
  /** Which new chat it started in, or null for a chat that existed. */
  newChat: number | null
  question: string
  /** How many saved messages the chat had before the question. */
  position: number
  /** The server has saved the question. */
  sent: boolean
  text: string
  /** What the assistant does now, such as "Searching your documents". */
  step: string | null
  status: 'running' | 'done' | 'stopped' | 'failed'
  failure: Failure | null
  /** Set when the model could not go on because of its daily limit. */
  usedUp: UsedUp | null
  /** The connection broke once, so nobody knows what the assistant has done. */
  uncertain: boolean
  /** What became of each confirmation, such as "3 notes deleted". */
  decisions: Record<number, string>
}

/** The daily limit of a model is reached. */
export type UsedUp = {
  model: { id: string; name: string }
  /** When it answers again, or null when the service did not say it. */
  freeAt: number | null
  /** A model that may still answer. */
  other: { id: string; name: string } | null
}

export type Failure = {
  /** refused: not saved. server: saved, but no answer. connection: lost during the answer. */
  kind: 'refused' | 'server' | 'connection'
  reason: string
}

/** What the server sends while it answers. */
export type ChatEvent =
  | { event: 'conversation'; data: { id: number; title: string } }
  | { event: 'status'; data: { state: string; step: number } }
  | { event: 'step'; data: { label: string } }
  | { event: 'token'; data: { text: string } }
  /** All the text until now: the last line of a cut-off answer is written again. */
  | { event: 'text_replaced'; data: { text: string } }
  | { event: 'task_created'; data: { task: CreatedTask } }
  | { event: 'confirmation'; data: Confirmation }
  | {
      event: 'model_used_up'
      data: Omit<UsedUp, 'freeAt'> & { free_in_seconds: number | null }
    }
  | { event: 'error'; data: { message: string } }
  | { event: 'done'; data: AnswerExtras }
