import { Clock } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router'

import { Button } from '@/shared/ui/Button'
import { Dialog } from '@/shared/ui/Dialog'
import { IconButton } from '@/shared/ui/IconButton'

import { useChatStore } from '../hooks/chatContext'
import { ChatList } from './ChatList'
import styles from './PhoneChats.module.css'

/** The clock in the header of phones, which have no sidebar with recent chats. */
export function PhoneChats() {
  const [open, setOpen] = useState(false)
  const store = useChatStore()
  const navigate = useNavigate()
  const close = () => setOpen(false)

  function startNewChat() {
    close()
    store.startNewChat()
    void navigate('/chat')
  }

  return (
    <>
      <IconButton label="Recent chats" onClick={() => setOpen(true)}>
        <Clock size={16} aria-hidden="true" />
      </IconButton>
      <Dialog open={open} onClose={close} title="Recent chats">
        <div className={styles.chats}>
          <ChatList onOpen={close} />
        </div>
        <Button variant="primary" onClick={startNewChat} className={styles.new}>
          New chat
        </Button>
      </Dialog>
    </>
  )
}
