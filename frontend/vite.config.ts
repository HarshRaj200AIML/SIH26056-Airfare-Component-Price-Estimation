import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// 8011 by default: port 8000 is reserved for the NeuroGenesis AI API on this machine.
const API_TARGET = process.env.VITE_API_PROXY_TARGET ?? 'http://127.0.0.1:8011'

// Same-origin proxy used by both the dev server and `vite preview`, so a build with an empty
// VITE_API_BASE_URL can be exercised exactly as it would run behind a reverse proxy.
const proxy = {
  '/api': { target: API_TARGET, changeOrigin: true },
  '/health': { target: API_TARGET, changeOrigin: true },
  '/ready': { target: API_TARGET, changeOrigin: true },
  '/openapi.json': { target: API_TARGET, changeOrigin: true },
}

const allowedHosts = process.env.__VITE_ADDITIONAL_SERVER_ALLOWED_HOSTS?.split(',')
  .map((host) => host.trim())
  .filter(Boolean)

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    proxy,
    ...(allowedHosts?.length ? { allowedHosts } : {}),
  },
  // Production-build preview (staging parity): SPA fallback + the same proxy, no dev transform.
  preview: {
    host: '0.0.0.0',
    port: 4173,
    proxy,
    ...(allowedHosts?.length ? { allowedHosts } : {}),
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/tests/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
    restoreMocks: true,
    // Vitest's 5 s default is a per-test wall-clock budget, but jsdom + userEvent tests here take
    // 1.3–2.2 s each alone and exceed it only when eleven files share the CPU (observed: 3 failures
    // in parallel, 0 with --no-file-parallelism). Raising the budget keeps every assertion intact and
    // removes the load-dependent flake; it does not relax what the tests check.
    testTimeout: 20_000,
    hookTimeout: 20_000,
  },
})
