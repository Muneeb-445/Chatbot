import { setupServer } from 'msw/node'

/** The fake API. Tests add their answers with server.use(http.get('/api/...', ...)). */
export const server = setupServer()
