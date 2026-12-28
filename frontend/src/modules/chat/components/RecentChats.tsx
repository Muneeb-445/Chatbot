import { Plus } from 'lucide-react'
import { Link } from 'react-router'

import { useChatStore } from '../hooks/chatContext'
import { ChatList } from './ChatList'
import styles from './RecentChats.module.css'

export function RecentChats() {
  const store = useChatStore()

  return (
    <section aria-labelledby="recent-chats" className={styles.recent}>
      <div className={styles.header}>
        <h2 id="recent-chats" className={styles.title}>
          Recent
        </h2>
        <Link
          to="/chat"
          aria-label="New chat"
          title="New chat"
          onClick={() => store.startNewChat()}
          className={styles.new}
        >
          <Plus size={16} aria-hidden="true" />
        </Link>
      </div>
      <ChatList />
    </section>
  )
}
