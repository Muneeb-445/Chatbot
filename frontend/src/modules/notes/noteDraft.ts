import { ApiError } from '@/shared/api/errors'
import { getToken } from '@/shared/api/token'

import { createNote, updateNote } from './api/notesApi'
import type { Note, NoteText } from './types'

export const UNTITLED = 'Untitled note'
export const MAX_BODY = 20_000
const SAVE_DELAY = 1000

const EMPTY: NoteText = { title: '', body: '', tags: '' }
const FIELDS = ['title', 'body', 'tags'] as const

export type DraftState = {
  /** null until the server has the note. */
  id: number | null
  text: NoteText
  status: 'saved' | 'waiting' | 'failed'
  /** Why the last save failed. */
  problem: string | null
  editedAt: string | null
}

type DraftEvents = {
  onSaved: (note: Note) => void
  /** Only for a note that is no longer open, so nobody sees its editor. */
  onFailedInBackground: (state: DraftState) => void
}

let lastKey = 0

/**
 * The text of one note while it is being edited, and the saving of it.
 *
 * It is not part of a component, because saving must go on after the user opens another
 * note or page. Only one save runs at a time, so an old one cannot overwrite a new one.
 */
export class NoteDraft {
  /** Stays the same when a new note gets its ID, so the editor keeps the cursor. */
  readonly key = ++lastKey
  /** Whether its editor is on the page. */
  isOpen = false

  private address: string
  private state: DraftState
  private savedText: NoteText
  private timer: ReturnType<typeof setTimeout> | null = null
  private saving = false
  private discarded = false
  private readonly token = getToken()
  private readonly events: DraftEvents
  private readonly listeners = new Set<() => void>()

  constructor(address: string, note: Note | null, events: DraftEvents) {
    this.address = address
    this.events = events
    this.savedText = note ? textOf(note) : EMPTY
    this.state = {
      id: note?.id ?? null,
      text: this.savedText,
      status: 'saved',
      problem: null,
      editedAt: note?.updated_at ?? null,
    }
  }

  getState = () => this.state

  subscribe = (listener: () => void) => {
    this.listeners.add(listener)
    return () => {
      this.listeners.delete(listener)
    }
  }

  /** Is this the draft for a page address? True for its note ID and for where it was opened. */
  belongsTo(address: string) {
    return this.address === address || `${this.state.id}` === address
  }

  /** Remember the address, so the draft is still found when its note loses its ID. */
  openAt(address: string) {
    this.address = address
    return this
  }

  setOpen(isOpen: boolean) {
    this.isOpen = isOpen
  }

  /** Change the text. It is saved when nothing changes for a moment. */
  change(changes: Partial<NoteText>) {
    this.stopTimer()
    this.update({ text: { ...this.state.text, ...changes }, problem: null })
    if (this.hasChanges()) {
      this.update({ status: 'waiting' })
      this.timer = setTimeout(() => void this.save(), SAVE_DELAY)
    } else if (!this.saving) {
      this.update({ status: 'saved' })
    }
  }

  /** Save now, without waiting for the end of typing. */
  async save() {
    this.stopTimer()
    if (this.saving) return // the loop below sees the newer text

    this.saving = true
    while (!this.discarded && this.timer === null && this.hasChanges()) {
      if (getToken() !== this.token) {
        this.discard() // another user may be signed in by now
        break
      }
      const { text } = this.state
      this.update({ status: 'waiting', problem: null })
      try {
        if ([...text.body].length > MAX_BODY) {
          throw new Error(`A note can have ${MAX_BODY.toLocaleString('en')} characters at most.`)
        }
        const note = await this.send(text)
        if (this.discarded) break
        this.savedText = text
        this.update({
          id: note.id,
          editedAt: note.updated_at,
          status: this.hasChanges() ? 'waiting' : 'saved',
        })
        this.events.onSaved(note)
      } catch (error) {
        if (!this.discarded) this.fail(error)
        break
      }
    }
    this.saving = false
  }

  /** Take over a change made elsewhere, such as by the assistant. Unsaved text wins. */
  sync(note: Note) {
    if (this.saving || this.hasChanges()) return
    const { id, editedAt } = this.state
    if (id !== note.id || !editedAt || new Date(note.updated_at) <= new Date(editedAt)) return
    this.savedText = textOf(note)
    this.update({ text: this.savedText, editedAt: note.updated_at })
  }

  /** Stop saving, because the note is deleted or the user is gone. */
  discard() {
    this.discarded = true
    this.stopTimer()
    this.update({ status: 'saved', problem: null })
  }

  private send(text: NoteText) {
    const { id } = this.state
    // The server needs a title
    const clean = { ...text, title: text.title.trim() || UNTITLED }
    if (id === null) return createNote(clean)
    // Only what changed, so a change made elsewhere to the rest is kept
    const changed = FIELDS.filter((field) => text[field] !== this.savedText[field])
    return updateNote(id, Object.fromEntries(changed.map((field) => [field, clean[field]])))
  }

  private fail(error: unknown) {
    let problem = error instanceof Error ? error.message : 'Please try again.'
    if (error instanceof ApiError && error.status === 404) {
      this.savedText = EMPTY
      this.update({ id: null }) // the next save creates it again
      problem = 'This note was deleted. Try again to keep it as a new note.'
    }
    this.stopTimer()
    this.update({ status: 'failed', problem })
    if (!this.isOpen && getToken() === this.token) this.events.onFailedInBackground(this.state)
  }

  private hasChanges() {
    const { id, text } = this.state
    if (id === null) return FIELDS.some((field) => text[field].trim())
    return FIELDS.some((field) => text[field] !== this.savedText[field])
  }

  private stopTimer() {
    if (this.timer) clearTimeout(this.timer)
    this.timer = null
  }

  private update(changes: Partial<DraftState>) {
    this.state = { ...this.state, ...changes }
    this.listeners.forEach((listener) => listener())
  }
}

function textOf({ title, body, tags }: Note): NoteText {
  return { title, body, tags }
}
