import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  resolve: { tsconfigPaths: true }, // '@/...' means src/...
  server: {
    port: 5173,
    strictPort: true,
    // The browser sees one address, so the backend needs no CORS change
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
  test: {
    environment: 'jsdom',
    testTimeout: 25_000,
    setupFiles: './src/test/setup.ts',
  },
})
