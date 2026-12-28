import { render, screen } from '@testing-library/react'
import { expect, test } from 'vitest'

import { Markdown } from './Markdown'

test('shows headings, lists, tables and links', () => {
  render(<Markdown text={'## Plan\n\n- one\n\n| A | B |\n|---|---|\n| 1<br>2 | 3 |\n\n[x](https://x.y)'} />)

  expect(screen.getByRole('heading', { level: 3, name: 'Plan' })).toBeInTheDocument()
  expect(screen.getByRole('listitem')).toHaveTextContent('one')
  expect(screen.getAllByRole('cell')[0]?.innerHTML).toMatch(/^1<br>\s*2$/)
  expect(screen.getByRole('link', { name: 'x' })).toHaveAttribute('rel', 'noopener noreferrer')
})

test('runs no HTML or scripts and loads no pictures', () => {
  const { container } = render(
    <Markdown
      text={'<img src=x onerror=alert(1)>\n\n![secret](https://evil.example/?q=1)\n\n[y](javascript:alert(1))'}
    />,
  )

  expect(container.querySelector('img')).toBeNull()
  expect(container).toHaveTextContent('<img src=x onerror=alert(1)>')
  expect(container).toHaveTextContent('secret')
  expect(container.innerHTML).not.toContain('javascript:')
  expect(container.innerHTML).not.toContain('evil.example')
})
