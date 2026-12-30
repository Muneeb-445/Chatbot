import type { QueryClient } from '@tanstack/react-query'

import type { Document } from '@/modules/documents'
import { getSelectedModel } from '@/modules/models'
import { storeTask } from '@/modules/tasks'
import { ApiError } from '@/shared/api/errors'

import { fetchConversation } from './api/chatApi'
import { streamChat } from './api/streamChat'
import { hasSavedAnswer } from './chatItems'
import type { ConversationDetail, Failure, Run } from './types'

/** A PDF for the next question. */
export type Attachment = {
  id: number
  name: string
  /** null while it is being uploaded. */
  document: Document | null
  /** Why it could not be uploaded. */
  problem: string | null
}

/** What is in the message box of a chat. */
export type Draft = { text: string; attachments: Attachment[] }
export const EMPTY_DRAFT: Draft = { text: '', attachments: [] }

type State = {
  runs: Run[]
  /** Unsent messages of each chat. "new" is for a new chat. */
  drafts: Record<string, Draft>
  /** Counts up, so that every new chat starts empty. */
  newChat: number
  /** The address that "Chat" in the navigation opens. */
  lastPath: string
}

export const CONVERSATIONS_KEY = ['conversations']
export const conversationKey = (id: number | null) => [...CONVERSATIONS_KEY, id]
/** The name of a chat's unsent message in the state. */
export const draftKey = (chatId: number | null) => String(chatId ?? 'new')

// Drawing every single word would keep the browser busy with a long answer
const DRAW_EVERY_MS = 50

/**
 * The answers that are being written. It lives above the pages: opening another page must not
 * stop an answer, because the server saves it only when it is complete.
 */
export class ChatStore {
  #state: State = { runs: [], drafts: {}, newChat: 1, lastPath: '/chat' }
  #listeners = new Set<() => void>()
  #controllers = new Map<number, AbortController>()
  #lastId = 0
  readonly #queryClient: QueryClient

  constructor(queryClient: QueryClient) {
    this.#queryClient = queryClient
  }

  getState = () => this.#state

  subscribe = (listener: () => void) => {
    this.#listeners.add(listener)
    return () => this.#listeners.delete(listener)
  }

  setLastPath(lastPath: string) {
    if (lastPath !== this.#state.lastPath) this.#set({ lastPath })
  }

  setText(chatId: number | null, text: string) {
    this.#changeDraft(chatId, (draft) => ({ ...draft, text }))
  }

  /** The message is sent. */
  clearDraft(chatId: number | null) {
    this.#changeDraft(chatId, () => EMPTY_DRAFT)
  }

  attach(chatId: number | null, name: string, upload: Promise<Document>) {
    const id = ++this.#lastId
    const attachment: Attachment = { id, name, document: null, problem: null }
    this.#changeDraft(chatId, (draft) => ({
      ...draft,
      attachments: [...draft.attachments, attachment],
    }))
    upload.then(
      (document) => this.#changeAttachment(id, { document }),
      (error: Error) => this.#changeAttachment(id, { problem: error.message }),
    )
  }

  /** Take a PDF out of the message. It stays in Documents. */
  detach(chatId: number | null, id: number) {
    this.#changeDraft(chatId, (draft) => ({
      ...draft,
      attachments: draft.attachments.filter((attachment) => attachment.id !== id),
    }))
  }

  #changeDraft(chatId: number | null, change: (draft: Draft) => Draft) {
    const { drafts } = this.#state
    const key = draftKey(chatId)
    this.#set({ drafts: { ...drafts, [key]: change(drafts[key] ?? EMPTY_DRAFT) } })
  }

  /** In any chat: a new chat may have got its ID during the upload. */
  #changeAttachment(id: number, changes: Partial<Attachment>) {
    const drafts = Object.entries(this.#state.drafts).map(([key, draft]) => {
      const attachments = draft.attachments.map((a) => (a.id === id ? { ...a, ...changes } : a))
      return [key, { ...draft, attachments }]
    })
    this.#set({ drafts: Object.fromEntries(drafts) as State['drafts'] })
  }

  /** Make /chat empty again. An answer that is being written there goes on. */
  startNewChat() {
    this.#set({ newChat: this.#state.newChat + 1 })
  }

  send(chatId: number | null, question: string, position: number) {
    const id = ++this.#lastId
    const newChat = chatId === null ? this.#state.newChat : null
    const run: Run = {
      id,
      chatId,
      newChat,
      question,
      position,
      sent: false,
      text: '',
      step: null,
      status: 'running',
      failure: null,
      usedUp: null,
      uncertain: false,
      citations: [],
      tasks: [],
      confirmations: [],
      decisions: {},
    }
    // A question that was refused makes room for the next one
    const runs = this.#state.runs.filter(
      (old) =>
        old.sent || old.status !== 'failed' || old.chatId !== chatId || old.newChat !== newChat,
    )
    this.#set({ runs: [...runs, run] })
    this.#start(run)
  }

  /** Try a failed question again, also with another model. The server never saves it twice. */
  retry(id: number, modelId?: string) {
    const run = this.#state.runs.find((r) => r.id === id)
    if (run?.status !== 'failed') return
    this.#change(id, { status: 'running', text: '', step: null, failure: null, usedUp: null })
    this.#start(run, modelId)
  }

  /** Remember what became of a confirmation. */
  decide(id: number, index: number, result: string) {
    const run = this.#state.runs.find((r) => r.id === id)
    if (run) this.#change(id, { decisions: { ...run.decisions, [index]: result } })
  }

  /** "run" is how it was before: with a failure for another try. */
  #start(run: Run, modelId?: string) {
    const controller = new AbortController()
    this.#controllers.set(run.id, controller)
    void this.#answer(run, controller.signal, modelId)
  }

  stop(id: number) {
    if (this.#state.runs.find((run) => run.id === id)?.status !== 'running') return
    this.#controllers.get(id)?.abort()
    this.#change(id, { status: 'stopped', step: null })
    this.#refresh()
  }

  stopChat(chatId: number) {
    this.#state.runs.filter((run) => run.chatId === chatId).forEach((run) => this.stop(run.id))
  }

  /** The session is over. */
  stopAll() {
    this.#controllers.forEach((controller) => controller.abort())
  }

  async #answer(run: Run, signal: AbortSignal, modelId?: string) {
    const { id, chatId, question } = run
    let { sent, tasks } = run
    let { confirmations } = run
    let text = ''
    let timer: ReturnType<typeof setTimeout> | undefined
    const draw = (changes: Partial<Run> = {}) => {
      clearTimeout(timer)
      timer = undefined
      if (!signal.aborted) this.#change(id, { text, step: null, ...changes })
    }
    const fail = (failure: Failure) => {
      const uncertain = run.uncertain || failure.kind === 'connection'
      draw({ status: 'failed', failure, uncertain })
      this.#refresh()
    }

    try {
      if (run.failure?.kind === 'connection' && (await this.#wasAnswered(run, signal))) {
        draw({ status: 'done' })
        this.#refresh()
        return
      }
      // The choice may still be on its way to the server, so it is sent with the question
      const model = modelId ?? getSelectedModel(this.#queryClient)
      const body = sent
        ? { conversation_id: chatId, retry: true as const, model }
        : { conversation_id: chatId, message: question, model }
      for await (const { event, data } of streamChat(body, signal)) {
        if (signal.aborted) return
        if (event === 'conversation') {
          if (chatId === null) this.#openNewChat(data.id, data.title)
          sent = true
          this.#change(id, { chatId: data.id, sent })
          void this.#queryClient.invalidateQueries({ queryKey: CONVERSATIONS_KEY, exact: true })
        } else if (event === 'step') {
          draw({ step: data.label })
        } else if (event === 'token') {
          text += data.text
          timer ??= setTimeout(draw, DRAW_EVERY_MS)
        } else if (event === 'text_replaced') {
          text = data.text
          timer ??= setTimeout(draw, DRAW_EVERY_MS)
        } else if (event === 'task_created') {
          // The task card compares with this list, to see which tasks are gone
          const now = new Date().toISOString()
          storeTask(this.#queryClient, { ...data.task, created_at: now, updated_at: now })
          tasks = [...tasks, data.task]
          this.#change(id, { tasks })
        } else if (event === 'confirmation') {
          confirmations = [...confirmations, data]
          this.#change(id, { confirmations })
        } else if (event === 'model_used_up') {
          const { model, other, free_in_seconds } = data
          const freeAt = free_in_seconds === null ? null : Date.now() + free_in_seconds * 1000
          this.#change(id, { usedUp: { model, other, freeAt } })
        } else if (event === 'error') {
          fail({ kind: 'server', reason: data.message })
          return
        } else if (event === 'done') {
          draw({ status: 'done', citations: data.citations })
          this.#refresh()
          return
        }
      }
      if (!signal.aborted) fail({ kind: 'connection', reason: '' })
    } catch (error) {
      if (signal.aborted) return
      const known = error instanceof ApiError
      const reason = known ? error.message : 'Something went wrong. Please try again.'
      const wasRefused = known && error.status !== 0
      fail({ kind: !sent ? 'refused' : wasRefused ? 'server' : 'connection', reason })
    } finally {
      clearTimeout(timer)
      this.#controllers.delete(id)
    }
  }

  /** After a lost connection: the server may have finished the answer anyway. */
  async #wasAnswered(run: Run, signal: AbortSignal) {
    if (run.chatId === null) return false
    const chat = await fetchConversation(run.chatId, signal)
    if (!signal.aborted) this.#queryClient.setQueryData(conversationKey(run.chatId), chat)
    return hasSavedAnswer(chat.messages ?? [], run)
  }

  /** The new chat has an ID now. Its title is known, so nothing has to be loaded. */
  #openNewChat(id: number, title: string) {
    const now = new Date().toISOString()
    this.#queryClient.setQueryData<ConversationDetail>(conversationKey(id), {
      id,
      title,
      summary: '',
      created_at: now,
      updated_at: now,
      messages: [],
    })
    const { new: typedMeanwhile = EMPTY_DRAFT, ...drafts } = this.#state.drafts
    this.#set({ drafts: { ...drafts, [id]: typedMeanwhile } })
  }

  /** The assistant can change tasks, notes and memories, so everything is loaded again. */
  #refresh() {
    void this.#queryClient.invalidateQueries()
  }

  #change(id: number, changes: Partial<Run>) {
    this.#set({
      runs: this.#state.runs.map((run) => (run.id === id ? { ...run, ...changes } : run)),
    })
  }

  #set(changes: Partial<State>) {
    this.#state = { ...this.#state, ...changes }
    this.#listeners.forEach((listener) => listener())
  }
}
