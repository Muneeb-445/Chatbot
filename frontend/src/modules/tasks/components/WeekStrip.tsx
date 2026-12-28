import { formatLongDay, fromDayKey, nextDays, type DayKey } from '@/shared/lib/dates'

import type { Task } from '../types'
import styles from './WeekStrip.module.css'

type WeekStripProps = {
  today: DayKey
  open: Task[]
  /** null: all days are shown. */
  selected: DayKey | null
  onSelect: (day: DayKey | null) => void
}

/** Seven days from today. A dot marks days with open tasks, a click shows only that day. */
export function WeekStrip({ today, open, selected, onSelect }: WeekStripProps) {
  return (
    <div role="group" aria-label="Show one day" className={styles.week}>
      {nextDays(today, 7).map((day) => {
        const count = open.filter((task) => task.due_date === day).length
        const date = fromDayKey(day)
        const isSelected = day === selected
        const isMarked = isSelected || (selected === null && day === today)
        return (
          <button
            key={day}
            type="button"
            aria-pressed={isSelected}
            aria-label={`${formatLongDay(day)}, ${count} open`}
            onClick={() => onSelect(isSelected ? null : day)}
            className={`${styles.day} ${isMarked ? styles.marked : ''}`}
          >
            <span className={styles.name}>
              {day === today ? 'Today' : date.toLocaleDateString('en-GB', { weekday: 'short' })}
            </span>
            <span className={styles.number}>{date.getDate()}</span>
            <span className={count > 0 ? styles.dot : styles.noDot} />
          </button>
        )
      })}
    </div>
  )
}
