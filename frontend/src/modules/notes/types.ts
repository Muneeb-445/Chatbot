import type { components } from '@/shared/api/schema'

export type Note = components['schemas']['NoteOut']
export type NoteText = Pick<Note, 'title' | 'body' | 'tags'>
