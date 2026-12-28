import * as DropdownMenu from '@radix-ui/react-dropdown-menu'
import { Ellipsis } from 'lucide-react'
import { useRef } from 'react'

import { IconButton } from './IconButton'
import styles from './Menu.module.css'

export type MenuItem = {
  label: string
  onSelect: () => void
  danger?: boolean
}

type MenuProps = {
  /** What the menu is for, such as "Options for Shopping list". */
  label: string
  items: MenuItem[]
}

/** The "..." button and its menu. */
export function Menu({ label, items }: MenuProps) {
  const chosen = useRef<MenuItem | null>(null)

  // Act after the focus is back on the button. A dialog opened here then returns it there too
  function runChosenItem() {
    const item = chosen.current
    chosen.current = null
    if (item) queueMicrotask(item.onSelect)
  }

  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger asChild>
        <IconButton label={label}>
          <Ellipsis size={16} aria-hidden="true" />
        </IconButton>
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content
          align="end"
          sideOffset={4}
          className={styles.menu}
          onCloseAutoFocus={runChosenItem}
        >
          {items.map((item) => (
            <DropdownMenu.Item
              key={item.label}
              onSelect={() => {
                chosen.current = item
              }}
              className={`${styles.item} ${item.danger ? styles.danger : ''}`}
            >
              {item.label}
            </DropdownMenu.Item>
          ))}
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  )
}
