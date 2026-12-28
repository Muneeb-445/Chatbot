import { Button } from './Button'
import { Dialog, DialogActions } from './Dialog'

type ConfirmDialogProps = {
  open: boolean
  title: string
  description: string
  /** What the red button does, such as "Delete note". */
  confirmLabel: string
  onConfirm: () => void
  onClose: () => void
  /** While it is being deleted. */
  busy?: boolean
}

/** Ask before something is deleted. */
export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel,
  onConfirm,
  onClose,
  busy = false,
}: ConfirmDialogProps) {
  return (
    <Dialog open={open} onClose={onClose} title={title} description={description}>
      <DialogActions>
        <Button variant="plain" onClick={onClose}>
          Cancel
        </Button>
        <Button variant="danger-outline" onClick={onConfirm} disabled={busy}>
          {confirmLabel}
        </Button>
      </DialogActions>
    </Dialog>
  )
}
