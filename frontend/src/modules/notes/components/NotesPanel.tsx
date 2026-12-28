import { useState } from 'react'

import { useDebounced } from '@/shared/hooks/useDebounced'
import { Banner } from '@/shared/ui/Banner'
import { TextField } from '@/shared/ui/TextField'

import { useNoteSearch } from '../hooks/useNotes'
import type { Note } from '../types'
import { NoteList } from './NoteList'
import { ListLoading } from './NotesLoading'
import styles from './NotesPanel.module.css'

/** The search and the list. Without `notes`, they are still loading. */
export function NotesPanel({ notes }: { notes: Note[] | undefined }) {
  const [text, setText] = useState('')
  const typed = text.trim()
  const settled = useDebounced(typed, 300)
  const query = typed && settled // an emptied search shows all notes at once
  const { data: hits, isError, isFetching, refetch } = useNoteSearch(query)

  // The list has the newest text, and no deleted notes
  const found =
    query && hits && notes && !isError
      ? hits.flatMap((hit) => notes.find(({ id }) => id === hit.id) ?? [])
      : null

  return (
    <div className={styles.panel}>
      <div className={styles.search}>
        <TextField
          label="Search by meaning"
          hideLabel
          type="search"
          placeholder="Search by meaning"
          maxLength={500}
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
      </div>
      {query && isError && (
        <div className={styles.banner}>
          <Banner title="Search is unavailable" stacked onRetry={() => void refetch()}>
            Showing all your notes instead.
          </Banner>
        </div>
      )}
      {notes ? (
        <div className={styles.notes} aria-busy={query !== '' && isFetching}>
          {found?.length === 0 ? (
            <p className={styles.message}>No notes matched your search.</p>
          ) : notes.length === 0 ? (
            <p className={styles.message}>No notes yet.</p>
          ) : (
            <NoteList notes={found ?? notes} />
          )}
        </div>
      ) : (
        <ListLoading />
      )}
    </div>
  )
}
