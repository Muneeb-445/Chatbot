import { useLayoutEffect, type ReactNode } from 'react'
import { Link } from 'react-router'

import { readTheme, showTheme } from '@/shared/lib/theme'

import { Agent } from '../components/Agent'
import { BuiltWith } from '../components/BuiltWith'
import { ClosingLogo } from '../components/ClosingLogo'
import { Features } from '../components/Features'
import { Header } from '../components/Header'
import { LiveDemo } from '../components/LiveDemo'
import { Requests } from '../components/Requests'
import { Reveal } from '../components/Reveal'
import { Statement } from '../components/Statement'
import styles from './LandingPage.module.css'

type SectionProps = { id: string; title: string; intro: string; children: ReactNode }

function Section({ id, title, intro, children }: SectionProps) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className={`${styles.wide} ${styles.section}`}>
      <Reveal className={styles.sectionHead}>
        <h2 id={`${id}-title`}>{title}</h2>
        <p>{intro}</p>
      </Reveal>
      {children}
    </section>
  )
}

/** What visitors see first. Signed-in users never get here. */
export default function LandingPage() {
  // The design of this page is dark only. The visitor's own theme comes back with the next page
  useLayoutEffect(() => {
    showTheme('dark')
    return () => showTheme(readTheme())
  }, [])

  return (
    <div id="top" className={styles.page}>
      <title>Personal Assistant · Ask once. Consider it done.</title>
      <Header />
      <main>
        <div className={styles.wide}>
          <div className={styles.opening}>
            <h1 className={styles.headline}>
              <span>Ask once.</span>{' '}
              <span>Consider it done.</span>
            </h1>
            <div className={styles.intro}>
              <p>
                Personal Assistant is an AI workspace for your chats, tasks, notes and PDFs. Tell it
                what you need in plain words. It reads, writes things down and makes the list.
              </p>
              <Link to="/register" className={styles.create}>
                Create your account
              </Link>
            </div>
          </div>
          <LiveDemo />
        </div>

        <Requests />

        <Section
          id="how-it-works"
          title="One request. As many steps as it takes."
          intro="Give it a goal, not a list of instructions. It plans, looks things up, does the work and reports back."
        >
          <Reveal>
            <Agent />
          </Reveal>
        </Section>

        <div className={styles.wide}>
          <Statement />
        </div>

        <Section
          id="features"
          title="Everything you’d hand to a good assistant"
          intro="Go on, try them. Every card here works."
        >
          <Features />
        </Section>

        <Section id="built-with" title="Built with" intro="Turn a card over to see the job it does.">
          <BuiltWith />
        </Section>

        <Reveal className={styles.closing}>
          <ClosingLogo />
          <h2>
            Less searching.
            <br />
            More doing.
          </h2>
          <Link to="/register" className={styles.create}>
            Create your account
          </Link>
        </Reveal>
      </main>
      <footer className={styles.footer}>
        <p>Personal Assistant</p>
        <p>Your everyday AI assistant</p>
      </footer>
    </div>
  )
}
