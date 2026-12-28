import { Check, Minus } from 'lucide-react'

import { PASSWORD_RULES } from '../passwordRules'
import styles from './PasswordRules.module.css'

/** What the password needs. Each dash becomes a tick while typing. */
export function PasswordRules({ id, password }: { id: string; password: string }) {
  return (
    <ul id={id} className={styles.rules}>
      {PASSWORD_RULES.map(({ label, test }) => {
        const met = test(password)
        const Icon = met ? Check : Minus
        return (
          <li key={label} className={met ? styles.met : undefined}>
            <Icon size={12} role="img" aria-label={met ? 'Done:' : 'Missing:'} />
            {label}
          </li>
        )
      })}
    </ul>
  )
}
