import { useState, type SubmitEvent } from 'react'

import { Button } from '@/shared/ui/Button'
import { ConfirmDialog } from '@/shared/ui/ConfirmDialog'
import { Dialog, DialogActions } from '@/shared/ui/Dialog'
import { Menu } from '@/shared/ui/Menu'
import { TextField } from '@/shared/ui/TextField'
import { useToast } from '@/shared/ui/toastContext'

import { useDeleteConversation, useRenameConversation } from '../hooks/useConversations'

type ConversationMenuProps = {
  id: number
  title: string
  onDeleted: () => void
}

/** "..." in the header: rename or delete the open chat. */
export function ConversationMenu({ id, title, onDeleted }: ConversationMenuProps) {
  const [open, setOpen] = useState<'rename' | 'delete' | null>(null)
  const deleting = useDeleteConversation(id)
  const showToast = useToast()
  const close = () => setOpen(null)

  return (
    <>
      <Menu
        label={`Options for ${title}`}
        items={[
          { label: 'Rename', onSelect: () => setOpen('rename') },
          { label: 'Delete', onSelect: () => setOpen('delete'), danger: true },
        ]}
      />
      <Dialog open={open === 'rename'} onClose={close} title="Rename chat">
        <RenameForm id={id} title={title} onClose={close} />
      </Dialog>
      <ConfirmDialog
        open={open === 'delete'}
        title="Delete this chat?"
        description={`"${title}" and its messages will be removed. Tasks and notes made in it stay. This can’t be undone.`}
        confirmLabel="Delete chat"
        busy={deleting.isPending}
        onConfirm={() =>
          deleting.mutate(undefined, {
            onSuccess: () => {
              showToast('Chat deleted')
              onDeleted()
            },
            onError: (error) => showToast(error.message, 'danger'),
            onSettled: close,
          })
        }
        onClose={close}
      />
    </>
  )
}

function RenameForm({ id, title, onClose }: { id: number; title: string; onClose: () => void }) {
  const [name, setName] = useState(title)
  const renaming = useRenameConversation(id)

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    if (name.trim()) renaming.mutate(name.trim(), { onSuccess: onClose })
  }

  return (
    <form onSubmit={submit} style={{ marginTop: 16 }}>
      <TextField
        label="Name"
        value={name}
        maxLength={120}
        onChange={(event) => setName(event.target.value)}
        onFocus={(event) => event.target.select()}
        error={renaming.error?.message}
      />
      <DialogActions>
        <Button variant="plain" onClick={onClose}>
          Cancel
        </Button>
        <Button type="submit" variant="primary" disabled={!name.trim() || renaming.isPending}>
          Save
        </Button>
      </DialogActions>
    </form>
  )
}
