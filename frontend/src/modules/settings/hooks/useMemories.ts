import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { clearMemories, deleteMemory, fetchMemories } from '../api/settingsApi'
import type { Memory } from '../types'

const MEMORIES_KEY = ['memories']

export function useMemories() {
  return useQuery({ queryKey: MEMORIES_KEY, queryFn: ({ signal }) => fetchMemories(signal) })
}

/** Forget one memory, or all of them without an ID. */
export function useForget() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id?: number) => (id === undefined ? clearMemories() : deleteMemory(id)),
    onSuccess: (_, id) => {
      queryClient.setQueryData<Memory[]>(
        MEMORIES_KEY,
        (memories) => memories?.filter((memory) => id !== undefined && memory.id !== id),
      )
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: MEMORIES_KEY }),
  })
}
