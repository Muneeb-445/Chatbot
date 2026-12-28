import { File, MessageSquare, Settings2, SquareCheck, TextAlignStart, type LucideIcon } from 'lucide-react'

import { useLastChatPath } from '@/modules/chat'

export type NavItem = { to: string; label: string; icon: LucideIcon }

const OTHER_PAGES: NavItem[] = [
  { to: '/tasks', label: 'Tasks', icon: SquareCheck },
  { to: '/notes', label: 'Notes', icon: TextAlignStart },
  { to: '/documents', label: 'Documents', icon: File },
]

/** "Chat" goes back to the chat that was open last. */
export function useMainPages(): NavItem[] {
  return [{ to: useLastChatPath(), label: 'Chat', icon: MessageSquare }, ...OTHER_PAGES]
}

export const SETTINGS_PAGE: NavItem = { to: '/settings', label: 'Settings', icon: Settings2 }
