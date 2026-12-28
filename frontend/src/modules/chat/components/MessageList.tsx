import type { ReactNode } from 'react'

import type { ChatItem } from '../chatItems'
import { useFollowText } from '../hooks/useFollowText'
import styles from './MessageList.module.css'
import { AssistantMessage, UserMessage } from './Messages'

type MessageListProps = {
  chatId: number | null
  items: ChatItem[]
  /** Instead of messages, such as while loading. */
  children?: ReactNode
}

export function MessageList({ chatId, items, children }: MessageListProps) {
  const newest = items.at(-1)?.run?.id ?? 0
  const { box, onScroll } = useFollowText(`${chatId}-${newest}`)

  return (
    <div ref={box} onScroll={onScroll} className={styles.scroll}>
      <div className={styles.messages}>
        {children ??
          items.map((item, i) =>
            // Messages are only added at the end, so the position is a stable key
            item.role === 'user' ? (
              <UserMessage key={i} text={item.text} />
            ) : (
              <AssistantMessage key={i} item={item} isLast={i === items.length - 1} />
            ),
          )}
      </div>
    </div>
  )
}
