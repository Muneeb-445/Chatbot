// Conversations, messages, and streaming answers
import { lazy } from 'react'

export { ChatStreamProvider } from './components/ChatStreamProvider'
export { RecentChats } from './components/RecentChats'
export { useLastChatPath } from './hooks/chatContext'

export const ChatPage = lazy(() => import('./pages/ChatPage'))
