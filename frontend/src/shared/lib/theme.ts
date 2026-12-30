export type Theme = 'system' | 'light' | 'dark'

// index.html uses the same name to set the theme before the first paint
const STORAGE_KEY = 'assistant_theme'

export function readTheme(): Theme {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    return saved === 'light' || saved === 'dark' ? saved : 'system'
  } catch {
    return 'system' // the browser blocks storage
  }
}

/** Change the colours of the page without remembering it. */
export function showTheme(theme: Theme) {
  if (theme === 'system') delete document.documentElement.dataset.theme
  else document.documentElement.dataset.theme = theme
}

export function applyTheme(theme: Theme) {
  showTheme(theme)
  try {
    localStorage.setItem(STORAGE_KEY, theme)
  } catch {
    // The theme still applies until the page is closed
  }
}
