import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import {
  deleteConversation,
  fetchConversation,
  fetchConversations,
  renameConversation,
} from '../api/chatApi'
import { conversationKey, CONVERSATIONS_KEY } from '../chatStore'
import type { Conversation, ConversationDetail } from '../types'

/** The user's chats, most recently used first. */
export function useConversations() {
  return useQuery({
    queryKey: CONVERSATIONS_KEY,
    queryFn: ({ signal }) => fetchConversations(signal),
  })
}

/** One chat with its messages. */
export function useConversation(id: number | null) {
  return useQuery({
    queryKey: conversationKey(id),
    queryFn: ({ signal }) => fetchConversation(id ?? 0, signal),
    enabled: id !== null,
  })
}

export function useRenameConversation(id: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (title: string) => renameConversation(id, title),
    onSuccess: ({ title }) => {
      queryClient.setQueryData<ConversationDetail>(
        conversationKey(id),
        (chat) => chat && { ...chat, title },
      )
      queryClient.setQueryData<Conversation[]>(CONVERSATIONS_KEY, (chats) =>
        chats?.map((chat) => (chat.id === id ? { ...chat, title } : chat)),
      )
    },
  })
}

export function useDeleteConversation(id: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => deleteConversation(id),
    onSuccess: () => {
      queryClient.setQueryData<Conversation[]>(CONVERSATIONS_KEY, (chats) =>
        chats?.filter((chat) => chat.id !== id),
      )
    },
  })
}
