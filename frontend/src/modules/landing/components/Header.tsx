import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'

import { Logo } from '@/shared/ui/Logo'

import styles from './Header.module.css'

/** Stays at the top. Its line shows how much of the page has been read. */
export function Header() {
  const line = useRef<HTMLSpanElement>(null)
  const [scrolled, setScrolled] = useState(false)

  useEffect(() => {
    const update = () => {
      const { scrollHeight, clientHeight } = document.documentElement
      const progress = window.scrollY / Math.max(1, scrollHeight - clientHeight)
      line.current?.style.setProperty('--read', `${Math.min(1, progress)}`)
      setScrolled(window.scrollY > 8)
    }
    update()
    window.addEventListener('scroll', update, { passive: true })
    return () => window.removeEventListener('scroll', update)
  }, [])

  return (
    <header className={`${styles.header} ${scrolled ? styles.scrolled : ''}`}>
      <div className={styles.content}>
        <a href="#top" className={styles.brand}>
          <Logo size={34} alive />
          Personal Assistant
        </a>
        <nav aria-label="On this page" className={styles.nav}>
          <a href="#how-it-works">How it works</a>
          <a href="#features">Features</a>
          <a href="#built-with">Built with</a>
        </nav>
        <Link to="/login" className={styles.signIn}>
          Sign in
        </Link>
      </div>
      <span ref={line} aria-hidden="true" className={styles.line} />
    </header>
  )
}
