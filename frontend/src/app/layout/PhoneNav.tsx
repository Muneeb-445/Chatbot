import { NavLink } from 'react-router'

import { SETTINGS_PAGE, useMainPages } from './navigation'
import styles from './PhoneNav.module.css'

/** The bar at the bottom, instead of the sidebar. */
export function PhoneNav() {
  const pages = useMainPages()

  return (
    <nav aria-label="Main" className={styles.nav}>
      {[...pages, SETTINGS_PAGE].map(({ to, label, icon: Icon }) => (
        <NavLink key={label} to={to} className={styles.link}>
          <Icon size={16} aria-hidden="true" className={styles.icon} />
          {label}
        </NavLink>
      ))}
    </nav>
  )
}
