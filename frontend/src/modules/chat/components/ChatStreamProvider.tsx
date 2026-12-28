import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState, type ReactNode } from 'react'

import { ChatStore } from '../chatStore'
import { ChatContext } from '../hooks/chatContext'

/** Keeps answers running while other pages are open, until the user signs out. */
export function ChatStreamProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [store] = useState(() => new ChatStore(queryClient))

  useEffect(() => () => store.stopAll(), [store])

  return <ChatContext value={store}>{children}</ChatContext>
}
