import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { deleteNote, fetchNotes, searchNotes } from '../api/notesApi'
import type { Note } from '../types'

export const NOTES_KEY = ['notes', 'list']

/** All notes of the user, last edited first. */
export function useNotes() {
  return useQuery({ queryKey: NOTES_KEY, queryFn: ({ signal }) => fetchNotes(signal) })
}

/** Search by meaning. An answer to an older text is ignored, because the text is in the key. */
export function useNoteSearch(query: string) {
  return useQuery({
    queryKey: ['notes', 'search', query],
    queryFn: ({ signal }) => searchNotes(query, signal),
    enabled: query !== '',
    placeholderData: keepPreviousData,
    retry: false, // all notes are shown instead, with a button to try again
  })
}

export function useDeleteNote() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: deleteNote,
    onSuccess: (_, id) => {
      queryClient.setQueryData<Note[]>(NOTES_KEY, (notes) => notes?.filter((n) => n.id !== id))
      void queryClient.invalidateQueries({ queryKey: NOTES_KEY })
    },
  })
}
