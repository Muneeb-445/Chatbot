import { Check, ChevronDown } from 'lucide-react'
import { useState, type RefObject } from 'react'

import { Button } from '@/shared/ui/Button'
import { Popover } from '@/shared/ui/Popover'

import { useModels, useSelectModel } from '../hooks/useModels'
import styles from './ModelMenu.module.css'

type ModelMenuProps = {
  /** The menu opens above this, at its left edge. */
  anchor: RefObject<HTMLElement | null>
}

/** Shows which model answers, and lets the user choose another one. */
export default function ModelMenu({ anchor }: ModelMenuProps) {
  const { models, selected } = useModels()
  const { mutate: select } = useSelectModel()
  const [open, setOpen] = useState(false)

  // Without the list the chat still works, with the saved model
  if (!models || !selected) return null

  return (
    <Popover
      open={open}
      onOpenChange={setOpen}
      title="Model"
      align="start"
      anchor={anchor}
      trigger={
        <Button variant="plain" aria-label={`Model: ${selected.name}`} className={styles.trigger}>
          <span className={styles.current}>{selected.name}</span>
          <ChevronDown size={14} aria-hidden="true" className={styles.chevron} />
        </Button>
      }
    >
      <ul className={styles.list}>
        {models.map((model) => {
          const isSelected = model.id === selected.id
          return (
            <li key={model.id}>
              <button
                type="button"
                aria-pressed={isSelected}
                data-autofocus={isSelected || undefined}
                onClick={() => {
                  setOpen(false)
                  if (!isSelected) select(model.id)
                }}
                className={styles.model}
              >
                <span className={styles.text}>
                  <span className={styles.name}>{model.name}</span>
                  <span className={styles.description}>{model.description}</span>
                </span>
                {isSelected && <Check size={16} aria-hidden="true" />}
              </button>
            </li>
          )
        })}
      </ul>
    </Popover>
  )
}
