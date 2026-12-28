import '@testing-library/jest-dom/vitest'
import { cleanup, configure } from '@testing-library/react'
import { afterAll, afterEach, beforeAll, vi } from 'vitest'

import { server } from './server'

// The code of a page is loaded when it is opened. In tests that can take 5 seconds the first time
configure({ asyncUtilTimeout: 10_000 })

// jsdom has no screen: tests see the desktop layout, unless they replace this
vi.stubGlobal('matchMedia', () => ({
  matches: false,
  addEventListener() {},
  removeEventListener() {},
}))

// jsdom has no layout, so there is nothing to observe
vi.stubGlobal(
  'ResizeObserver',
  class {
    observe() {}
    unobserve() {}
    disconnect() {}
  },
)

// A request without a fake answer fails the test, so tests never reach a real server
beforeAll(() => server.listen({ onUnhandledFrame: 'error' }))
afterEach(() => {
  cleanup()
  server.resetHandlers()
})
afterAll(() => server.close())
