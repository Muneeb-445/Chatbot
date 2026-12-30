import { ArrowLeft, FileText, Search, SquareCheck } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link, useLocation } from 'react-router'

import { Logo } from '@/shared/ui/Logo'

import styles from './AuthLayout.module.css'
import { AuthPreview } from './AuthPreview'

const BENEFITS = [
  {
    icon: FileText,
    title: 'Skip the reading',
    text: 'Ask your PDFs and get answers with page numbers.',
  },
  {
    icon: SquareCheck,
    title: 'Say it, it’s listed',
    text: 'One sentence becomes a tidy list of tasks.',
  },
  {
    icon: Search,
    title: 'Forget the filename',
    text: 'Find notes by what you meant, not what you typed.',
  },
]

type AuthLayoutProps = {
  /** The name of the browser tab. */
  pageTitle: string
  headline: [string, string]
  intro: string
  title: string
  subtitle: string
  children: ReactNode
  /** The link to the other of the two pages. */
  other: { question: string; label: string; to: string }
}

/** The form on one side, what the app does on the other. Phones show only the headline of it. */
export function AuthLayout({
  pageTitle,
  headline,
  intro,
  title,
  subtitle,
  children,
  other,
}: AuthLayoutProps) {
  const { state } = useLocation()

  return (
    <div className={styles.layout}>
      <title>{`${pageTitle} · Personal Assistant`}</title>
      <aside aria-label="About Personal Assistant" className={styles.about}>
        <Link to="/" className={styles.brand}>
          <Logo size={52} />
          <span>
            <span className={styles.name}>Personal Assistant</span>
            <span className={styles.tagline}>Your everyday AI assistant</span>
          </span>
        </Link>
        <p className={styles.headline}>
          {headline[0]}
          <br />
          {headline[1]}
        </p>
        <p className={styles.intro}>{intro}</p>
        <div className={styles.preview}>
          <AuthPreview />
        </div>
        <ul className={styles.benefits}>
          {BENEFITS.map(({ icon: Icon, title: benefit, text }) => (
            <li key={benefit}>
              <Icon size={18} strokeWidth={1.75} aria-hidden="true" />
              <p className={styles.benefit}>{benefit}</p>
              <p className={styles.benefitText}>{text}</p>
            </li>
          ))}
        </ul>
      </aside>
      <Link to="/" className={styles.home}>
        <ArrowLeft size={16} aria-hidden="true" />
        Home
      </Link>
      <main className={styles.main}>
        <div className={styles.content}>
          <h1 className={styles.title}>{title}</h1>
          <p className={styles.subtitle}>{subtitle}</p>
          {children}
          <p className={styles.other}>
            {other.question}{' '}
            {/* The state holds the page to open after signing in */}
            <Link to={other.to} state={state} className={styles.link}>
              {other.label}
            </Link>
          </p>
        </div>
      </main>
    </div>
  )
}
