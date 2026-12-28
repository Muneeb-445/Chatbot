import { Logo } from '@/shared/ui/Logo'
import { StatusDot } from '@/shared/ui/StatusDot'

import { useAssistantStatus } from '../hooks/useAssistantStatus'
import styles from './AssistantSection.module.css'
import { SettingsSection } from './SettingsSection'

export function AssistantSection() {
  const { data: status, isFetching } = useAssistantStatus()

  return (
    <SettingsSection
      icon={<Logo size={28} />}
      title="Assistant"
      description={
        status === 'mock'
          ? 'Offline test mode. Replies are prepared examples.'
          : 'Replies are generated through the Groq API.'
      }
      action={
        <div role="status" className={styles.status}>
          {isFetching && status !== 'connected' ? (
            'Checking'
          ) : status === 'connected' ? (
            <StatusDot tone="success">Connected</StatusDot>
          ) : status === 'not_connected' ? (
            <StatusDot tone="danger">Not connected</StatusDot>
          ) : status === 'mock' ? (
            <StatusDot tone="warning">Test mode</StatusDot>
          ) : (
            'Unknown'
          )}
        </div>
      }
    />
  )
}
