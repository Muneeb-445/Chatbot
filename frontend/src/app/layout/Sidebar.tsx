import { NavLink } from 'react-router'

import { useUser } from '@/modules/auth'
import { RecentChats } from '@/modules/chat'
import { Logo } from '@/shared/ui/Logo'

import { SETTINGS_PAGE, useMainPages, type NavItem } from './navigation'
import styles from './Sidebar.module.css'

function SidebarLink({ to, label, icon: Icon, title }: NavItem & { title?: string }) {
  return (
    <NavLink to={to} title={title} className={styles.link}>
      <Icon size={16} aria-hidden="true" className={styles.icon} />
      <span className={styles.label}>{label}</span>
    </NavLink>
  )
}

export function Sidebar() {
  const { email } = useUser()
  const pages = useMainPages()

  return (
    <aside className={styles.sidebar}>
      <div className={styles.brand}>
        <Logo size={24} />
        Personal Assistant
      </div>
      <nav aria-label="Main" className={styles.nav}>
        {pages.map((page) => (
          <SidebarLink key={page.label} {...page} />
        ))}
      </nav>
      <RecentChats />
      <SidebarLink {...SETTINGS_PAGE} label={email} title={`Settings for ${email}`} />
    </aside>
  )
}
