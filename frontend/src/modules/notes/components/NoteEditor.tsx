import { ArrowLeft } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router'

import { formatDay } from '@/shared/lib/dates'
import { Banner } from '@/shared/ui/Banner'
import { ConfirmDialog } from '@/shared/ui/ConfirmDialog'
import { Menu } from '@/shared/ui/Menu'
import { useToast } from '@/shared/ui/toastContext'

import { useOpenDraft } from '../hooks/useNoteDraft'
import { useDeleteNote } from '../hooks/useNotes'
import { UNTITLED, type DraftState, type NoteDraft } from '../noteDraft'
import type { Note } from '../types'
import styles from './NoteEditor.module.css'

type NoteEditorProps = {
  draft: NoteDraft
  /** The note as the server has it. */
  note: Note | undefined
  /** The page address, which changes when a new note gets its ID. */
  address: string
}

export function NoteEditor({ draft, note, address }: NoteEditorProps) {
  const state = useOpenDraft(draft, note)
  const { id, text, status, problem } = state
  const navigate = useNavigate()
  const showToast = useToast()
  const deletion = useDeleteNote()
  const [asking, setAsking] = useState(false)
  const titleRef = useRef<HTMLTextAreaElement>(null)
  const bodyRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    if (id !== null && `${id}` !== address) void navigate(`/notes/${id}`, { replace: true })
  }, [id, address, navigate])

  useEffect(() => {
    if (draft.getState().id === null) titleRef.current?.focus()
  }, [draft])

  function remove() {
    if (id === null) return
    deletion.mutate(id, {
      onSuccess: () => {
        draft.discard()
        showToast('Note deleted')
        void navigate('/notes', { replace: true })
      },
      onError: (error) => {
        setAsking(false)
        showToast(error.message, 'danger')
      },
    })
  }

  return (
    <article aria-label={text.title || UNTITLED} className={styles.editor}>
      <div className={styles.bar}>
        <Link to="/notes" aria-label="Back to all notes" className={styles.back}>
          <ArrowLeft size={18} aria-hidden="true" />
        </Link>
        <p className={styles.status}>{statusText(state)}</p>
        {id !== null && (
          <Menu
            label="Options for this note"
            items={[{ label: 'Delete', danger: true, onSelect: () => setAsking(true) }]}
          />
        )}
      </div>

      {status === 'failed' && (
        <Banner title="Not saved" onRetry={() => void draft.save()}>
          {problem}
        </Banner>
      )}

      <textarea
        ref={titleRef}
        aria-label="Title"
        rows={1}
        maxLength={200}
        placeholder={UNTITLED}
        className={styles.title}
        value={text.title}
        onChange={(event) => draft.change({ title: event.target.value.replace(/\s*\n\s*/g, ' ') })}
        onKeyDown={(event) => {
          if (event.key !== 'Enter' || event.nativeEvent.isComposing) return
          event.preventDefault()
          bodyRef.current?.focus()
        }}
      />
      <input
        aria-label="Tags"
        maxLength={300}
        placeholder="Add tags"
        className={styles.tags}
        value={text.tags}
        onChange={(event) => draft.change({ tags: event.target.value })}
      />
      <textarea
        ref={bodyRef}
        aria-label="Text"
        placeholder="Write something"
        className={styles.body}
        value={text.body}
        onChange={(event) => draft.change({ body: event.target.value })}
      />

      <ConfirmDialog
        open={asking}
        title="Delete this note?"
        description={`"${text.title || UNTITLED}" will be removed. This can’t be undone.`}
        confirmLabel="Delete note"
        busy={deletion.isPending}
        onConfirm={remove}
        onClose={() => setAsking(false)}
      />
    </article>
  )
}

function statusText({ status, editedAt }: DraftState) {
  if (status === 'waiting') return 'Saving'
  if (status === 'failed') return 'Not saved'
  return editedAt ? `Edited ${formatDay(editedAt)}` : 'New note'
}
