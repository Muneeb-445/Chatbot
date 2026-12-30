import { useState, type ReactNode } from 'react'

import { useTheme } from '@/shared/hooks/useTheme'
import { Banner } from '@/shared/ui/Banner'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Checkbox } from '@/shared/ui/Checkbox'
import { ConfirmDialog } from '@/shared/ui/ConfirmDialog'
import { EmptyState } from '@/shared/ui/EmptyState'
import { Logo } from '@/shared/ui/Logo'
import { Menu } from '@/shared/ui/Menu'
import { PasswordField } from '@/shared/ui/PasswordField'
import { Popover } from '@/shared/ui/Popover'
import { SegmentedControl } from '@/shared/ui/SegmentedControl'
import { Skeleton } from '@/shared/ui/Skeleton'
import { StatusDot } from '@/shared/ui/StatusDot'
import { TextArea } from '@/shared/ui/TextArea'
import { TextField } from '@/shared/ui/TextField'
import { useToast } from '@/shared/ui/toastContext'

import styles from './DevUi.module.css'

const COLOURS = [
  'bg', 'panel', 'raised', 'border', 'border-strong', 'text', 'text-muted', 'text-faint',
  'accent', 'icon-active', 'success', 'warning', 'danger',
]

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className={styles.section}>
      <h2>{title}</h2>
      <div className={styles.row}>{children}</div>
    </section>
  )
}

/** Every shared component in one place, to compare with docs/design. */
export default function DevUi() {
  const [theme, setTheme] = useTheme()
  const [filter, setFilter] = useState<'open' | 'done'>('open')
  const [asking, setAsking] = useState(false)
  const [isPopoverOpen, setPopoverOpen] = useState(false)
  const showToast = useToast()

  return (
    <main className={styles.page}>
      <SegmentedControl
        label="Theme"
        value={theme}
        onChange={setTheme}
        options={[
          { value: 'system', label: 'System' },
          { value: 'light', label: 'Light' },
          { value: 'dark', label: 'Dark' },
        ]}
      />

      <Section title="Colours">
        {COLOURS.map((name) => (
          <div key={name} className={styles.colour}>
            <span style={{ background: `var(--${name})` }} />
            {name}
          </div>
        ))}
      </Section>

      <Section title="Logo">
        {[96, 64, 40, 24, 16].map((size) => (
          <Logo key={size} size={size} />
        ))}
        <Logo size={56} mood="happy" />
      </Section>

      <Section title="Buttons">
        <Button variant="primary">New task</Button>
        <Button>View tasks</Button>
        <Button variant="plain">Undo all</Button>
        <Button variant="danger">Delete account</Button>
        <Button variant="danger-outline">Delete forever</Button>
        <Button variant="primary" disabled>
          Disabled
        </Button>
      </Section>

      <Section title="Inputs">
        <div className={styles.form}>
          <TextField label="Email" type="email" defaultValue="docker@gmail.com" />
          <PasswordField label="Password" />
          <TextField label="Confirm password" error="The passwords are different." />
          <TextArea label="Description" />
          <Button variant="primary" size="lg">
            Create account
          </Button>
        </div>
      </Section>

      <Section title="Card, checkbox, menu, status">
        <Card className={styles.wide}>
          {['Write unit tests', 'Create documentation'].map((title, i) => (
            <div key={title} className={styles.item}>
              <Checkbox label={title} defaultChecked={i === 1} />
              <span className={styles.grow}>{title}</span>
              <Menu
                label={`Options for ${title}`}
                items={[
                  { label: 'Edit', onSelect: () => showToast(`Edit ${title}`) },
                  { label: 'Delete', danger: true, onSelect: () => setAsking(true) },
                ]}
              />
            </div>
          ))}
        </Card>
        <StatusDot tone="success">Ready</StatusDot>
        <StatusDot tone="warning">Reading</StatusDot>
        <StatusDot tone="danger">No readable text found</StatusDot>
        <SegmentedControl
          label="Show"
          value={filter}
          onChange={setFilter}
          options={[
            { value: 'open', label: 'Open', count: 4 },
            { value: 'done', label: 'Done', count: 0 },
          ]}
        />
      </Section>

      <Section title="Popover">
        <Popover
          open={isPopoverOpen}
          onOpenChange={setPopoverOpen}
          title="Model"
          align="start"
          trigger={<Button>Open</Button>}
        >
          <p className={styles.popover}>On a phone this comes from the bottom of the screen.</p>
        </Popover>
      </Section>

      <Section title="Banners">
        <div className={styles.wide}>
          <Banner title="No reply came back" onRetry={() => showToast('Trying again')}>
            Your message is saved and no tasks were created.
          </Banner>
        </div>
        <div className={styles.narrow}>
          <Banner title="Search is unavailable" stacked onRetry={() => showToast('Failed', 'danger')}>
            Showing all your notes instead.
          </Banner>
        </div>
        <div className={styles.narrow}>
          <Banner>That email and password don’t match. Check both and try again.</Banner>
        </div>
      </Section>

      <Section title="Empty and loading">
        <EmptyState title="Nothing on your plate" mood="happy">
          Add one here, or ask for several at once in Chat.
        </EmptyState>
        <EmptyState title="Skip the reading. Just ask." align="center">
          Drop a PDF here, then ask about it in Chat. Every answer comes with page numbers.
        </EmptyState>
        <div className={styles.form}>
          <Skeleton />
          <Skeleton width="90%" />
          <Skeleton width="50%" />
        </div>
      </Section>

      <ConfirmDialog
        open={asking}
        title="Delete this task?"
        description="“Create documentation” will be removed. This can’t be undone."
        confirmLabel="Delete task"
        onConfirm={() => {
          setAsking(false)
          showToast('Task deleted')
        }}
        onClose={() => setAsking(false)}
      />
    </main>
  )
}
