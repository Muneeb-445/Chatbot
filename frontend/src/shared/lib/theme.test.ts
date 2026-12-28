import { beforeEach, expect, test } from 'vitest'

import { applyTheme, readTheme } from './theme'

beforeEach(() => {
  localStorage.clear()
  delete document.documentElement.dataset.theme
})

test('follows the device until a theme is chosen', () => {
  expect(readTheme()).toBe('system')

  localStorage.setItem('assistant_theme', 'nonsense')
  expect(readTheme()).toBe('system')
})

test('applies and remembers the chosen theme', () => {
  applyTheme('dark')
  expect(document.documentElement.dataset.theme).toBe('dark')
  expect(readTheme()).toBe('dark')

  applyTheme('system')
  expect(document.documentElement.dataset.theme).toBeUndefined()
  expect(readTheme()).toBe('system')
})
