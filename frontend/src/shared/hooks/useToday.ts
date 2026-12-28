import { useSyncExternalStore } from 'react'

import { toDayKey, type DayKey } from '@/shared/lib/dates'

function subscribe(onChange: () => void) {
  // A timer until midnight would be wrong after the computer has slept
  const timer = setInterval(onChange, 30_000)
  document.addEventListener('visibilitychange', onChange)
  return () => {
    clearInterval(timer)
    document.removeEventListener('visibilitychange', onChange)
  }
}

/** Today, also when the page stays open past midnight. */
export function useToday(): DayKey {
  return useSyncExternalStore(subscribe, () => toDayKey(new Date()))
}
