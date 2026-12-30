import * as RadixDialog from '@radix-ui/react-dialog'
import * as RadixPopover from '@radix-ui/react-popover'
import { useRef, type ReactElement, type ReactNode, type RefObject } from 'react'

import { PHONE, useMediaQuery } from '../hooks/useMediaQuery'
import styles from './Popover.module.css'

type PopoverProps = {
  open: boolean
  onOpenChange: (open: boolean) => void
  /** The button that opens it. It must pass its props on to a <button>. */
  trigger: ReactElement
  title: string
  /** Which edge of the anchor it follows. */
  align?: 'start' | 'end'
  /** What it is placed above, if not the button. */
  anchor?: RefObject<HTMLElement | null>
  children: ReactNode
}

/**
 * A small window above its button. On phones it comes from the bottom of the screen.
 * Inside, the element with data-autofocus gets the focus first.
 */
export function Popover(props: PopoverProps) {
  const isPhone = useMediaQuery(PHONE)
  return isPhone ? <Sheet {...props} /> : <Window {...props} />
}

function Window({ open, onOpenChange, trigger, title, align, anchor, children }: PopoverProps) {
  const content = useRef<HTMLDivElement>(null)

  return (
    <RadixPopover.Root open={open} onOpenChange={onOpenChange}>
      {anchor && <RadixPopover.Anchor virtualRef={anchor as RefObject<HTMLElement>} />}
      <RadixPopover.Trigger asChild>{trigger}</RadixPopover.Trigger>
      <RadixPopover.Portal>
        <RadixPopover.Content
          ref={content}
          side="top"
          align={align}
          sideOffset={8}
          collisionPadding={8}
          aria-label={title}
          onOpenAutoFocus={(event) => focusFirst(event, content.current)}
          className={`${styles.content} ${styles.window}`}
        >
          <h2 className={styles.title}>{title}</h2>
          {children}
        </RadixPopover.Content>
      </RadixPopover.Portal>
    </RadixPopover.Root>
  )
}

function Sheet({ open, onOpenChange, trigger, title, children }: PopoverProps) {
  const content = useRef<HTMLDivElement>(null)

  return (
    <RadixDialog.Root open={open} onOpenChange={onOpenChange}>
      <RadixDialog.Trigger asChild>{trigger}</RadixDialog.Trigger>
      <RadixDialog.Portal>
        <RadixDialog.Overlay className={styles.overlay} />
        <RadixDialog.Content
          ref={content}
          aria-describedby={undefined}
          onOpenAutoFocus={(event) => focusFirst(event, content.current)}
          className={`${styles.content} ${styles.sheet}`}
        >
          <RadixDialog.Title className={styles.title}>{title}</RadixDialog.Title>
          {children}
        </RadixDialog.Content>
      </RadixDialog.Portal>
    </RadixDialog.Root>
  )
}

/** Without such an element, Radix chooses one itself. */
function focusFirst(event: Event, content: HTMLElement | null) {
  const element = content?.querySelector<HTMLElement>('[data-autofocus]')
  if (!element) return
  event.preventDefault()
  element.focus()
}
