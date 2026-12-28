import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { afterEach, expect, test, vi } from 'vitest'

import { Banner } from './Banner'
import { ConfirmDialog } from './ConfirmDialog'
import { Menu } from './Menu'
import { ToastProvider } from './ToastProvider'
import { useToast } from './toastContext'

afterEach(() => vi.useRealTimers())

test('a menu opens, chooses and closes with the keyboard', async () => {
  const onDelete = vi.fn()
  render(
    <Menu
      label="Options for Shopping list"
      items={[
        { label: 'Edit', onSelect: vi.fn() },
        { label: 'Delete', onSelect: onDelete, danger: true },
      ]}
    />,
  )

  await userEvent.tab()
  await userEvent.keyboard('{Enter}{ArrowDown}{Enter}')

  await waitFor(() => expect(onDelete).toHaveBeenCalledOnce())
  expect(screen.queryByRole('menu')).not.toBeInTheDocument()
})

test('the focus returns to the menu button after a dialog', async () => {
  function Example() {
    const [asking, setAsking] = useState(false)
    return (
      <>
        <Menu label="Options" items={[{ label: 'Delete', onSelect: () => setAsking(true) }]} />
        <ConfirmDialog
          open={asking}
          title="Delete?"
          description="This can’t be undone."
          confirmLabel="Delete note"
          onConfirm={vi.fn()}
          onClose={() => setAsking(false)}
        />
      </>
    )
  }
  render(<Example />)

  await userEvent.click(screen.getByRole('button', { name: 'Options' }))
  await userEvent.click(screen.getByRole('menuitem', { name: 'Delete' }))
  expect(await screen.findByRole('dialog')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Cancel' }))

  await waitFor(() => expect(screen.getByRole('button', { name: 'Options' })).toHaveFocus())
})

test('a confirm dialog closes with Escape without deleting', async () => {
  const onConfirm = vi.fn()
  const onClose = vi.fn()
  const dialog = (busy: boolean) => (
    <ConfirmDialog
      open
      title="Delete this note?"
      description="This can’t be undone."
      confirmLabel="Delete note"
      onConfirm={onConfirm}
      onClose={onClose}
      busy={busy}
    />
  )
  const { rerender } = render(dialog(false))
  expect(screen.getByRole('dialog', { name: 'Delete this note?' })).toBeInTheDocument()

  await userEvent.keyboard('{Escape}')
  expect(onClose).toHaveBeenCalledOnce()
  expect(onConfirm).not.toHaveBeenCalled()

  rerender(dialog(true))
  expect(screen.getByRole('button', { name: 'Delete note' })).toBeDisabled()
})

test('a banner is announced and offers another try', async () => {
  const onRetry = vi.fn()
  render(
    <Banner title="Changes aren’t saving" onRetry={onRetry}>
      You can keep working.
    </Banner>,
  )
  expect(screen.getByRole('alert')).toHaveTextContent('Changes aren’t saving')

  await userEvent.click(screen.getByRole('button', { name: 'Try again' }))

  expect(onRetry).toHaveBeenCalledOnce()
})

test('a toast appears and disappears by itself', () => {
  vi.useFakeTimers()
  function Trigger() {
    const showToast = useToast()
    return <button onClick={() => showToast('Note deleted')}>go</button>
  }
  render(
    <ToastProvider>
      <Trigger />
    </ToastProvider>,
  )

  act(() => screen.getByText('go').click())
  expect(screen.getByRole('status')).toHaveTextContent('Note deleted')

  act(() => vi.advanceTimersByTime(5000))
  expect(screen.getByRole('status')).toBeEmptyDOMElement()
})
