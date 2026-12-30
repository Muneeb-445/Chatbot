import { useEffect, useMemo, useRef } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router'

import { ApiError } from '@/shared/api/errors'
import { PHONE, useMediaQuery } from '@/shared/hooks/useMediaQuery'
import type { NewChatState } from '@/shared/lib/newChat'
import { Banner } from '@/shared/ui/Banner'
import { EmptyState } from '@/shared/ui/EmptyState'
import { PageHeader } from '@/shared/ui/PageHeader'

import { buildItems } from '../chatItems'
import { draftKey, EMPTY_DRAFT } from '../chatStore'
import { Composer } from '../components/Composer'
import { ConversationMenu } from '../components/ConversationMenu'
import { MessageList } from '../components/MessageList'
import { MessagesLoading } from '../components/Messages'
import { NewChat } from '../components/NewChat'
import { PhoneChats } from '../components/PhoneChats'
import { UsedUpNotice } from '../components/UsedUpNotice'
import { useChatState, useChatStore } from '../hooks/chatContext'
import { useAttachments } from '../hooks/useAttachments'
import { useConversation, useConversations } from '../hooks/useConversations'
import type { Message } from '../types'
import styles from './ChatPage.module.css'

export default function ChatPage() {
  const isPhone = useMediaQuery(PHONE)
  const store = useChatStore()
  const { newChat } = useChatState()
  const { address, chatId } = useOpenChat()
  const { data: chat, error, refetch } = useConversation(Number.isNaN(chatId) ? null : chatId)
  const { data: chats } = useConversations()
  const navigate = useNavigate()

  const isGone = Number.isNaN(chatId) || (error instanceof ApiError && error.status === 404)
  const title =
    chatId === null
      ? 'New chat'
      : isGone
        ? 'Chat not found'
        : (chat?.title ?? chats?.find(({ id }) => id === chatId)?.title ?? 'Chat')

  // "Chat" in the navigation comes back here
  useEffect(() => {
    store.setLastPath(isGone ? '/chat' : address)
  }, [store, address, isGone])

  return (
    <>
      <PageHeader title={title}>
        {isPhone && <PhoneChats />}
        {chat && !isGone && (
          <ConversationMenu
            key={chat.id}
            id={chat.id}
            title={chat.title}
            onDeleted={() => {
              store.stopChat(chat.id)
              store.startNewChat()
              void navigate('/chat', { replace: true })
            }}
          />
        )}
      </PageHeader>
      {isGone ? (
        <div className={styles.message}>
          <EmptyState title="This chat is gone">
            It may have been deleted. <Link to="/chat">Start a new chat</Link>
          </EmptyState>
        </div>
      ) : (
        <OpenChat
          chatId={chatId}
          newChat={newChat}
          messages={chatId === null ? NO_MESSAGES : chat?.messages}
          onRetry={error && !chat ? () => void refetch() : undefined}
        />
      )}
    </>
  )
}

const NO_MESSAGES: Message[] = []

/**
 * Which chat is open. A new chat gets its ID with the first answer. The address changes then,
 * but for the page it is the same chat, so nothing on it starts again.
 */
function useOpenChat() {
  const { chatId } = useParams()
  const { pathname, state } = useLocation()
  const navigate = useNavigate()
  const store = useChatStore()
  const { runs, newChat } = useChatState()

  const question = (state as NewChatState | null)?.question
  const idInAddress = chatId === undefined ? null : /^\d+$/.test(chatId) ? Number(chatId) : NaN
  const startedHere = runs.find((run) => run.newChat === newChat && run.chatId !== null)?.chatId

  useEffect(() => {
    if (idInAddress !== null) {
      if (idInAddress === startedHere) store.startNewChat() // the next /chat is empty again
    } else if (question) {
      // "Ask about this" on another page
      store.startNewChat()
      store.setText(null, question)
      void navigate('/chat', { replace: true, state: null })
    } else if (startedHere) {
      void navigate(`/chat/${startedHere}`, { replace: true })
    }
  }, [store, navigate, idInAddress, startedHere, question])

  return { address: pathname, chatId: idInAddress ?? (question ? null : (startedHere ?? null)) }
}

type OpenChatProps = {
  chatId: number | null
  newChat: number
  /** Not set while they are loading. */
  messages: Message[] | undefined
  /** Set when loading has failed. */
  onRetry: (() => void) | undefined
}

function OpenChat({ chatId, newChat, messages, onRetry }: OpenChatProps) {
  const store = useChatStore()
  const { runs: allRuns, drafts } = useChatState()
  const input = useRef<HTMLTextAreaElement>(null)
  const draft = drafts[draftKey(chatId)] ?? EMPTY_DRAFT
  const { files, attach, detach } = useAttachments(chatId, draft.attachments)

  const runs = useMemo(
    () =>
      allRuns.filter((run) =>
        chatId === null ? run.newChat === newChat && run.chatId === null : run.chatId === chatId,
      ),
    [allRuns, chatId, newChat],
  )
  const items = useMemo(() => buildItems(messages ?? [], runs), [messages, runs])
  const running = runs.find((run) => run.status === 'running')
  const lastRun = items.at(-1)?.run

  function startWith(text: string) {
    store.setText(chatId, text)
    requestAnimationFrame(() => {
      input.current?.focus()
      input.current?.setSelectionRange(text.length, text.length)
    })
  }

  return (
    <>
      {messages && items.length === 0 ? (
        <NewChat onChoose={startWith} />
      ) : (
        <MessageList chatId={chatId} items={items}>
          {messages ? undefined : onRetry ? (
            <Banner title="This chat can’t be loaded" onRetry={onRetry}>
              Check your connection and try again.
            </Banner>
          ) : (
            <MessagesLoading />
          )}
        </MessageList>
      )}
      {lastRun?.usedUp && <UsedUpNotice key={lastRun.id} run={lastRun} usedUp={lastRun.usedUp} />}
      <Composer
        input={input}
        text={draft.text}
        onChange={(text) => store.setText(chatId, text)}
        files={files}
        onAttach={attach}
        onDetach={detach}
        onSend={(question) => {
          store.clearDraft(chatId)
          store.send(chatId, question, items.filter((item) => item.saved).length)
        }}
        onStop={running && (() => store.stop(running.id))}
        disabled={!messages}
      />
    </>
  )
}
