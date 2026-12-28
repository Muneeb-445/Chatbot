import { useTheme } from '@/shared/hooks/useTheme'
import type { Theme } from '@/shared/lib/theme'

import { SettingsSection } from './SettingsSection'
import styles from './ThemePicker.module.css'
import { ThemePreview } from './ThemePreview'

const THEMES: { value: Theme; label: string }[] = [
  { value: 'system', label: 'System' },
  { value: 'light', label: 'Light' },
  { value: 'dark', label: 'Dark' },
]

export function ThemePicker() {
  const [theme, setTheme] = useTheme()

  return (
    <SettingsSection
      title="Theme"
      description="Pick what’s easiest on your eyes. System follows your device."
    >
      <div role="radiogroup" aria-label="Theme" className={styles.themes}>
        {THEMES.map(({ value, label }) => (
          <label key={value} className={styles.card}>
            <input
              type="radio"
              name="theme"
              checked={value === theme}
              onChange={() => setTheme(value)}
              className={styles.input}
            />
            <ThemePreview theme={value} />
            <span className={styles.label}>{label}</span>
          </label>
        ))}
      </div>
    </SettingsSection>
  )
}
