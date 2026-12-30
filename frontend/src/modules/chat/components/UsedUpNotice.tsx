import { useEffect, useState } from 'react'

import { useModels, useSelectModel } from '@/modules/models'
import { Button } from '@/shared/ui/Button'

import { useChatStore } from '../hooks/chatContext'
import { formatWait } from '../formatWait'
import type { Run, UsedUp } from '../types'
import styles from './UsedUpNotice.module.css'

const UPDATE_EVERY_MS = 15_000

type UsedUpNoticeProps = {
  /** The last question of the chat. */
  run: Run
  usedUp: UsedUp
}

/** Says that the chosen model is used up, and offers another one. */
export function UsedUpNotice({ run, usedUp }: UsedUpNoticeProps) {
  const store = useChatStore()
  const { selected } = useModels()
  const { mutate: select } = useSelectModel()
  const { model, other, freeAt } = usedUp
  const now = useNow()

  // It is over, or the user has already chosen another model
  if (freeAt !== null && freeAt <= now) return null
  if (selected && selected.id !== model.id) return null

  function switchModel(id: string) {
    select(id)
    // After changes, such as new tasks, the server has saved an answer instead
    if (run.status === 'failed') store.retry(run.id, id)
  }

  return (
    <div role="status" className={styles.notice}>
      <p className={styles.text}>
        <strong>
          {model.name} is used up for {freeAt === null ? 'today' : 'now'}.
        </strong>{' '}
        {freeAt !== null && `Try again in ${formatWait(freeAt - now)}.`}
      </p>
      {other && <Button onClick={() => switchModel(other.id)}>Use {other.name}</Button>}
    </div>
  )
}

function useNow() {
  const [now, setNow] = useState(Date.now)
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), UPDATE_EVERY_MS)
    return () => clearInterval(timer)
  }, [])
  return now
}
