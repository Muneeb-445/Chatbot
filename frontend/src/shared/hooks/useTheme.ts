import { useState } from 'react'

import { applyTheme, readTheme, type Theme } from '@/shared/lib/theme'

/** The chosen theme, and a function to change and remember it. */
export function useTheme(): [Theme, (theme: Theme) => void] {
  const [theme, setTheme] = useState(readTheme)
  return [
    theme,
    (next) => {
      applyTheme(next)
      setTheme(next)
    },
  ]
}
