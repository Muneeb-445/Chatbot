import * as RadixDialog from '@radix-ui/react-dialog'
import { useRef, type ReactNode } from 'react'

import styles from './Dialog.module.css'

type DialogProps = {
  open: boolean
  onClose: () => void
  title: string
  description?: string
  children: ReactNode
}

/** A window above the page. Escape and a click next to it close it. */
export function Dialog({ open, onClose, title, description, children }: DialogProps) {
  // Radix returns the focus only to its own trigger button, which these dialogs do not have
  const focusedBefore = useRef<HTMLElement | null>(null)

  return (
    <RadixDialog.Root open={open} onOpenChange={(isOpen) => !isOpen && onClose()}>
      <RadixDialog.Portal>
        <RadixDialog.Overlay className={styles.overlay}>
          <RadixDialog.Content
            className={styles.dialog}
            onOpenAutoFocus={() => {
              focusedBefore.current = document.activeElement as HTMLElement | null
            }}
            onCloseAutoFocus={(event) => {
              event.preventDefault()
              focusedBefore.current?.focus()
            }}
            {...(description ? {} : { 'aria-describedby': undefined })}
          >
            <RadixDialog.Title className={styles.title}>{title}</RadixDialog.Title>
            {description && (
              <RadixDialog.Description className={styles.description}>
                {description}
              </RadixDialog.Description>
            )}
            {children}
          </RadixDialog.Content>
        </RadixDialog.Overlay>
      </RadixDialog.Portal>
    </RadixDialog.Root>
  )
}

/** The row of buttons at the end of a dialog. */
export function DialogActions({ children }: { children: ReactNode }) {
  return <div className={styles.actions}>{children}</div>
}
