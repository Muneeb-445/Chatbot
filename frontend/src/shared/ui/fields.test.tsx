import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, test, vi } from 'vitest'

import { PasswordField } from './PasswordField'
import { SegmentedControl } from './SegmentedControl'
import { TextField } from './TextField'

test('a field is connected to its label and error', () => {
  render(<TextField label="Email" error="Enter your email." />)

  const input = screen.getByLabelText('Email')
  expect(input).toBeInvalid()
  expect(input).toHaveAccessibleDescription('Enter your email.')
})

test('Show makes the password readable without sending the form', async () => {
  const onSubmit = vi.fn()
  render(
    <form onSubmit={onSubmit}>
      <PasswordField label="Password" />
    </form>,
  )
  const input = screen.getByLabelText('Password')
  await userEvent.type(input, 'secret1')
  expect(input).toHaveAttribute('type', 'password')

  await userEvent.click(screen.getByRole('button', { name: 'Show password' }))

  expect(input).toHaveAttribute('type', 'text')
  expect(input).toHaveValue('secret1')
  expect(onSubmit).not.toHaveBeenCalled()
})

test('a segmented control works with the keyboard', async () => {
  const onChange = vi.fn()
  const options = [
    { value: 'open', label: 'Open', count: 4 },
    { value: 'done', label: 'Done', count: 0 },
  ]
  render(<SegmentedControl label="Show" value="open" onChange={onChange} options={options} />)
  expect(screen.getByRole('radio', { name: 'Open 4' })).toBeChecked()

  await userEvent.tab()
  await userEvent.keyboard('{ArrowRight}')

  expect(onChange).toHaveBeenCalledWith('done')
})
