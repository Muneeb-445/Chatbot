import { useState } from 'react'

import { Banner } from '@/shared/ui/Banner'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { ConfirmDialog } from '@/shared/ui/ConfirmDialog'
import { Skeleton } from '@/shared/ui/Skeleton'
import { useToast } from '@/shared/ui/toastContext'

import { useForget, useMemories } from '../hooks/useMemories'
import type { Memory } from '../types'
import styles from './MemoriesSection.module.css'
import { SettingsSection } from './SettingsSection'

export function MemoriesSection() {
  const { data: memories, isError, refetch } = useMemories()
  const showToast = useToast()
  const clearing = useForget()
  const [asking, setAsking] = useState(false)

  function clearAll() {
    clearing.mutate(undefined, {
      onSuccess: () => showToast('Everything forgotten'),
      onError: (error) => showToast(error.message, 'danger'),
      onSettled: () => setAsking(false),
    })
  }

  return (
    <SettingsSection
      title="Saved memories"
      description="Things you’ve asked the assistant to remember."
      action={
        memories &&
        memories.length > 0 && (
          <Button variant="plain" onClick={() => setAsking(true)}>
            Clear all
          </Button>
        )
      }
    >
      <div className={styles.memories}>
        {memories ? (
          <Card>
            {memories.length > 0 ? (
              memories.map((memory) => <MemoryRow key={memory.id} memory={memory} />)
            ) : (
              <p className={styles.empty}>
                Nothing saved yet. In Chat, start a message with “Remember that”.
              </p>
            )}
          </Card>
        ) : isError ? (
          <Banner title="Your memories can’t be loaded" onRetry={() => void refetch()}>
            Check your connection and try again.
          </Banner>
        ) : (
          <Card>
            <div className={styles.empty}>
              <Skeleton width="60%" />
            </div>
          </Card>
        )}
      </div>

      <ConfirmDialog
        open={asking}
        title="Forget everything?"
        description="The assistant will no longer know what you asked it to remember. This can’t be undone."
        confirmLabel="Clear all"
        busy={clearing.isPending}
        onConfirm={clearAll}
        onClose={() => setAsking(false)}
      />
    </SettingsSection>
  )
}

function MemoryRow({ memory: { id, content } }: { memory: Memory }) {
  const showToast = useToast()
  const forgetting = useForget()

  return (
    <div className={styles.row}>
      <p className={styles.text}>{content}</p>
      <Button
        variant="plain"
        aria-label={`Forget: ${content}`}
        disabled={forgetting.isPending}
        onClick={() =>
          forgetting.mutate(id, { onError: (error) => showToast(error.message, 'danger') })
        }
      >
        Forget
      </Button>
    </div>
  )
}
