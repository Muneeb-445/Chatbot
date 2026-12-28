import { useId, type ReactNode } from 'react'

import styles from './SettingsSection.module.css'

type SettingsSectionProps = {
  title: string
  description: ReactNode
  /** In front of the title. */
  icon?: ReactNode
  /** On the right of the title. */
  action?: ReactNode
  children?: ReactNode
}

export function SettingsSection({
  title,
  description,
  icon,
  action,
  children,
}: SettingsSectionProps) {
  const titleId = useId()

  return (
    <section aria-labelledby={titleId} className={styles.section}>
      <div className={styles.head}>
        {icon}
        <div className={styles.text}>
          <h2 id={titleId} className={styles.title}>
            {title}
          </h2>
          <p className={styles.description}>{description}</p>
        </div>
        {action}
      </div>
      {children}
    </section>
  )
}
