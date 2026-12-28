import { useQueryClient, type QueryClient } from '@tanstack/react-query'
import { useEffect, useSyncExternalStore } from 'react'

import { getToken } from '@/shared/api/token'
import { useToast } from '@/shared/ui/toastContext'

import { NoteDraft, UNTITLED } from '../noteDraft'
import type { Note } from '../types'
import { NOTES_KEY } from './useNotes'

export const NEW = 'new'

type Drafts = {
  token: string | null
  list: Set<NoteDraft>
  warn: (event: BeforeUnloadEvent) => void
}

/** The open note, and notes that are still being saved. */
const draftsOfApp = new WeakMap<QueryClient, Drafts>()

function createDrafts(token: string | null): Drafts {
  const list = new Set<NoteDraft>()
  // On every page: a note may still be saving after the user left the notes
  const warn = (event: BeforeUnloadEvent) => {
    const unsaved = [...list].some((draft) => draft.getState().status !== 'saved')
    if (unsaved && getToken() === token) event.preventDefault()
  }
  window.addEventListener('beforeunload', warn)
  return { token, list, warn }
}

function draftsOf(queryClient: QueryClient) {
  const token = getToken()
  let drafts = draftsOfApp.get(queryClient)
  if (drafts?.token !== token) {
    if (drafts) window.removeEventListener('beforeunload', drafts.warn)
    drafts = createDrafts(token) // never show the text of the previous user
    draftsOfApp.set(queryClient, drafts)
  }
  return drafts.list
}

/** The draft for a page address. Calling it again returns the same one, so it is safe in render. */
export function useDraftFor(address: string | undefined, visit: string, notes: Note[]) {
  const queryClient = useQueryClient()
  const showToast = useToast()
  if (!address) return null

  const drafts = draftsOf(queryClient)
  const events = {
    onSaved: (saved: Note) => {
      // After sign-out there is no list, and it stays empty
      queryClient.setQueryData<Note[]>(
        NOTES_KEY,
        (old) => old && [saved, ...old.filter((note) => note.id !== saved.id)],
      )
      void queryClient.invalidateQueries({ queryKey: NOTES_KEY })
    },
    onFailedInBackground: ({ id, text }: { id: number | null; text: { title: string } }) =>
      showToast(
        id === null
          ? 'Your new note was not saved. Press "New note" to get it back.'
          : `"${text.title.trim() || UNTITLED}" was not saved. Open it to try again.`,
        'danger',
      ),
  }

  if (address === NEW) {
    // Every press of "New note" is a new visit. A new note that could not be saved comes back
    const known = [...drafts]
    const draft =
      known.find((d) => d.belongsTo(visit)) ??
      known.find((d) => !d.isOpen && d.getState().id === null && d.getState().status === 'failed') ??
      new NoteDraft(visit, null, events)
    drafts.add(draft)
    return draft.openAt(visit)
  }

  const known = [...drafts].find((d) => d.belongsTo(address))
  if (known) return known.openAt(address)
  const note = notes.find(({ id }) => `${id}` === address)
  if (!note) return null
  const draft = new NoteDraft(address, note, events)
  drafts.add(draft)
  return draft
}

/** Follow the draft while its editor is open. What is not saved yet is saved when it closes. */
export function useOpenDraft(draft: NoteDraft, note: Note | undefined) {
  const queryClient = useQueryClient()

  useEffect(() => {
    const drafts = draftsOf(queryClient)
    drafts.add(draft)
    draft.setOpen(true)

    const saveWhenHidden = () => {
      if (document.visibilityState === 'hidden') void draft.save()
    }
    document.addEventListener('visibilitychange', saveWhenHidden)

    return () => {
      document.removeEventListener('visibilitychange', saveWhenHidden)
      draft.setOpen(false)
      const forgetWhenSaved = () => {
        if (!draft.isOpen && draft.getState().status === 'saved') {
          drafts.delete(draft)
          stop()
        }
      }
      const stop = draft.subscribe(forgetWhenSaved)
      if (draft.getState().status !== 'failed') void draft.save()
      forgetWhenSaved()
    }
  }, [draft, queryClient])

  useEffect(() => {
    if (note) draft.sync(note)
  }, [draft, note])

  return useSyncExternalStore(draft.subscribe, draft.getState)
}
