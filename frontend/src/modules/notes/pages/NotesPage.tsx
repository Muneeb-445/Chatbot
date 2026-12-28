import { Link, Navigate, useLocation, useNavigate, useParams } from 'react-router'

import { PHONE, useMediaQuery } from '@/shared/hooks/useMediaQuery'
import { Banner } from '@/shared/ui/Banner'
import { Button } from '@/shared/ui/Button'
import { EmptyState } from '@/shared/ui/EmptyState'
import { PageHeader } from '@/shared/ui/PageHeader'

import { NoteEditor } from '../components/NoteEditor'
import { EditorLoading } from '../components/NotesLoading'
import { NotesPanel } from '../components/NotesPanel'
import { NEW, useDraftFor } from '../hooks/useNoteDraft'
import { useNotes } from '../hooks/useNotes'
import type { Note } from '../types'
import styles from './NotesPage.module.css'

export default function NotesPage() {
  const { noteId } = useParams()
  const navigate = useNavigate()
  const { data: notes, isError, refetch } = useNotes()

  return (
    <div className={`${styles.page} ${noteId ? styles.noteOpen : ''}`}>
      <div className={styles.header}>
        <PageHeader title="Notes">
          <Button variant="primary" onClick={() => void navigate(`/notes/${NEW}`)}>
            New note
          </Button>
        </PageHeader>
      </div>
      {!notes && isError ? (
        <div className={styles.message}>
          <Banner title="Your notes can’t be loaded" onRetry={() => void refetch()}>
            Check your connection and try again.
          </Banner>
        </div>
      ) : notes?.length === 0 && !noteId ? (
        <div className={styles.message}>
          <EmptyState title="Write it down. Find it later.">
            Start a note here, or ask in Chat to have one written. You can search by meaning, not
            just exact words.
          </EmptyState>
        </div>
      ) : (
        <div className={styles.columns}>
          <div className={styles.list}><NotesPanel notes={notes} /></div>
          <div className={styles.note}>
            {notes ? <OpenNote notes={notes} address={noteId} /> : <EditorLoading />}
          </div>
        </div>
      )}
    </div>
  )
}

function OpenNote({ notes, address }: { notes: Note[]; address: string | undefined }) {
  const isPhone = useMediaQuery(PHONE)
  const { key: visit } = useLocation()
  const draft = useDraftFor(address, visit, notes)

  if (!address) {
    // Phones show the list first, larger screens the newest note next to it
    const newest = notes[0]
    return newest && !isPhone ? <Navigate to={`/notes/${newest.id}`} replace /> : null
  }
  if (!draft) {
    return (
      <div className={styles.message}>
        <EmptyState title="This note is gone">
          It may have been deleted. <Link to="/notes">Show all notes</Link>
        </EmptyState>
      </div>
    )
  }
  const { id } = draft.getState()
  return (
    <NoteEditor
      key={draft.key}
      draft={draft}
      note={notes.find((note) => note.id === id)}
      address={address}
    />
  )
}
