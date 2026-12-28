import { useMutation, useQueryClient } from '@tanstack/react-query'

import { useDeleteTasks } from '@/modules/tasks'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { useToast } from '@/shared/ui/toastContext'

import { deleteNotes } from '../api/chatApi'
import type { Confirmation } from '../types'
import styles from './ConfirmCard.module.css'

const MAX_TITLES = 5

type ConfirmCardProps = {
  confirmation: Confirmation
  /** What became of it, such as "3 notes deleted". */
  result: string | undefined
  /** Not set for an answer of an earlier visit: its tasks and notes may have changed since. */
  onDecide: ((result: string) => void) | undefined
}

/** The assistant wants to delete something. Nothing happens before the user agrees. */
export function ConfirmCard({ confirmation, result, onDecide }: ConfirmCardProps) {
  const { action, target_id, target_ids, title, titles = title ? [title] : [] } = confirmation
  const kind = action === 'delete_notes' ? 'note' : 'task'
  const ids = target_ids ?? (target_id === undefined ? [] : [target_id])
  const count = (n: number) => (n === 1 ? `1 ${kind}` : `${n} ${kind}s`)

  const showToast = useToast()
  const deleteTasks = useDeleteTasks()
  const deleteSomeNotes = useDeleteNotes()
  const deleting = kind === 'note' ? deleteSomeNotes : deleteTasks

  if (!onDecide) return <p className={styles.result}>Request to delete {count(ids.length)}: closed</p>
  if (result) {
    return (
      <p role="status" className={styles.result}>
        {result}
      </p>
    )
  }

  const shown = titles.slice(0, MAX_TITLES)
  return (
    <Card role="group" aria-label={`Delete ${count(ids.length)}?`} className={styles.card}>
      <p className={styles.question}>Delete {count(ids.length)}?</p>
      <ul className={styles.titles}>
        {shown.map((name, i) => (
          <li key={i}>{name}</li>
        ))}
        {ids.length > shown.length && shown.length > 0 && <li>and {ids.length - shown.length} more</li>}
      </ul>
      <div className={styles.actions}>
        <p className={styles.warning}>This can’t be undone.</p>
        <Button
          variant="plain"
          disabled={deleting.isPending}
          onClick={() => onDecide('Cancelled. Nothing was deleted.')}
        >
          Cancel
        </Button>
        <Button
          variant="danger-outline"
          disabled={deleting.isPending}
          onClick={() =>
            // Not mutate(): its callbacks are skipped when the user opens another page
            deleting.mutateAsync(ids).then(
              (deleted) => onDecide(`${count(deleted)} deleted`),
              (error: Error) => showToast(error.message, 'danger'),
            )
          }
        >
          Delete
        </Button>
      </div>
    </Card>
  )
}

function useDeleteNotes() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (ids: number[]) => (await deleteNotes(ids)).deleted_count,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notes'] }),
  })
}
