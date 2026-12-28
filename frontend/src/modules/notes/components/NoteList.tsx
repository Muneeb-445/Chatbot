import { NavLink } from 'react-router'

import { formatDay } from '@/shared/lib/dates'

import type { Note } from '../types'
import styles from './NoteList.module.css'

export function NoteList({ notes }: { notes: Note[] }) {
  return (
    <ul className={styles.list}>
      {notes.map((note) => (
        <li key={note.id}>
          <NavLink to={`/notes/${note.id}`} className={styles.item}>
            <span className={styles.title}>{note.title}</span>
            <time dateTime={note.updated_at} className={styles.date}>
              {formatDay(note.updated_at)}
            </time>
            <span className={styles.preview}>{firstLine(note.body) || 'No text'}</span>
          </NavLink>
        </li>
      ))}
    </ul>
  )
}

function firstLine(body: string) {
  return body.trimStart().split('\n', 1)[0]
}
