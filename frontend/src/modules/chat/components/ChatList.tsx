import { NavLink } from 'react-router'

import { Button } from '@/shared/ui/Button'
import { Skeleton } from '@/shared/ui/Skeleton'

import { useConversations } from '../hooks/useConversations'
import styles from './ChatList.module.css'

/** The links to all chats, for the sidebar and the list on phones. */
export function ChatList({ onOpen }: { onOpen?: () => void }) {
  const { data: chats, isError, refetch } = useConversations()

  if (chats?.length === 0) return <p className={styles.message}>No chats yet.</p>
  if (chats) {
    return (
      <ul className={styles.list}>
        {chats.map((chat) => (
          <li key={chat.id}>
            <NavLink
              to={`/chat/${chat.id}`}
              title={chat.title}
              onClick={onOpen}
              className={styles.link}
            >
              {chat.title}
            </NavLink>
          </li>
        ))}
      </ul>
    )
  }
  return (
    <div className={styles.message}>
      {isError ? (
        <>
          <p>Chats can’t be loaded.</p>
          <Button onClick={() => refetch()}>Try again</Button>
        </>
      ) : (
        <>
          <Skeleton width="80%" />
          <Skeleton width="60%" />
        </>
      )}
    </div>
  )
}
