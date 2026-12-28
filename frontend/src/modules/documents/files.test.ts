import { expect, test } from 'vitest'

import { findFileProblem, formatSize } from './files'

function file(name: string, size: number) {
  const made = new File(['x'], name)
  Object.defineProperty(made, 'size', { value: size })
  return made
}

const MB = 1024 * 1024

test.each([
  ['policy.pdf', 1000, null],
  ['POLICY.PDF', 20 * MB, null],
  ['policy.pdf', 20 * MB + 1, 'This file is larger than 20 MB.'],
  ['policy.pdf', 0, 'This file is empty.'],
  ['policy.docx', 1000, 'Only PDF files can be added.'],
  ['policy.pdf.exe', 1000, 'Only PDF files can be added.'],
])('%s with %i bytes', (name, size, problem) => {
  expect(findFileProblem(file(name, size))).toBe(problem)
})

test('shows sizes like the design', () => {
  expect(formatSize(24_100)).toBe('24 KB')
  expect(formatSize(1.8 * MB)).toBe('1.8 MB')
  expect(formatSize(100)).toBe('1 KB')
})
