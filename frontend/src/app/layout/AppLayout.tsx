import { Suspense, useRef } from 'react'
import { Outlet } from 'react-router'

import { ChatStreamProvider } from '@/modules/chat'

import styles from './AppLayout.module.css'
import { PhoneNav } from './PhoneNav'
import { Sidebar } from './Sidebar'

/** The frame around every page: the sidebar, or the bottom navigation on phones. */
export function AppLayout() {
  const page = useRef<HTMLElement>(null)

  return (
    <ChatStreamProvider>
      <div className={styles.layout}>
        {/* With many chats, the keyboard would need a hundred steps through the sidebar */}
        <button type="button" className={styles.skip} onClick={() => page.current?.focus()}>
          Skip to content
        </button>
        <Sidebar />
        <main ref={page} tabIndex={-1} className={styles.page}>
          <Suspense>
            <Outlet />
          </Suspense>
        </main>
        <PhoneNav />
      </div>
    </ChatStreamProvider>
  )
}
