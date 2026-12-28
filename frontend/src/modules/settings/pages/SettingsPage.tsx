import { Banner } from '@/shared/ui/Banner'
import { PageHeader } from '@/shared/ui/PageHeader'

import { AccountHeader } from '../components/AccountHeader'
import { AssistantSection } from '../components/AssistantSection'
import { DeleteAccountSection } from '../components/DeleteAccountSection'
import { MemoriesSection } from '../components/MemoriesSection'
import { ThemePicker } from '../components/ThemePicker'
import { useAssistantStatus } from '../hooks/useAssistantStatus'
import styles from './SettingsPage.module.css'

export default function SettingsPage() {
  const { data: status, refetch } = useAssistantStatus()

  return (
    <>
      <PageHeader title="Settings">
        <p className={styles.saves}>Changes save automatically</p>
      </PageHeader>
      <div className={styles.scroll}>
        <div className={styles.content}>
          {status === 'not_connected' && (
            <div className={styles.banner}>
              <Banner title="The assistant can’t reach Groq" onRetry={() => void refetch()}>
                Tasks and notes still work. Chat may not answer until it reconnects.
              </Banner>
            </div>
          )}
          <AccountHeader />
          <ThemePicker />
          <AssistantSection />
          <MemoriesSection />
          <DeleteAccountSection />
        </div>
      </div>
    </>
  )
}
