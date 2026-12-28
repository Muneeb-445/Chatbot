import { createContext, useContext, useSyncExternalStore } from 'react'

import type { ChatStore } from '../chatStore'

export const ChatContext = createContext<ChatStore | null>(null)

export function useChatStore(): ChatStore {
  const store = useContext(ChatContext)
  if (!store) throw new Error('useChatStore needs a ChatStreamProvider above it.')
  return store
}

/** The state of the chats. The component is drawn again with every change. */
export function useChatState() {
  const store = useChatStore()
  return useSyncExternalStore(store.subscribe, store.getState)
}

/** The address of the last open chat, for the navigation. */
export function useLastChatPath() {
  const store = useChatStore()
  return useSyncExternalStore(store.subscribe, () => store.getState().lastPath)
}
