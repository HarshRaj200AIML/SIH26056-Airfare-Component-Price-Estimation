import '@testing-library/jest-dom/vitest'

import { cleanup } from '@testing-library/react'
import { afterAll, afterEach, beforeAll } from 'vitest'

import { server } from './server'

// jsdom lacks these APIs; several components and Recharts probe them.
beforeAll(() => {
  // MSW v3 renamed the option: an unhandled request is a test bug, so fail loudly.
  server.listen({ onUnhandledFrame: 'error' })

  if (!window.matchMedia) {
    window.matchMedia = ((query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addEventListener: () => {},
      removeEventListener: () => {},
      addListener: () => {},
      removeListener: () => {},
      dispatchEvent: () => false,
    })) as unknown as typeof window.matchMedia
  }

  const scopedWindow = window as unknown as { ResizeObserver?: typeof ResizeObserver }
  if (!scopedWindow.ResizeObserver) {
    class ResizeObserverStub {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
    scopedWindow.ResizeObserver = ResizeObserverStub as unknown as typeof ResizeObserver
  }
})

afterEach(() => {
  cleanup()
  server.resetHandlers()
  window.sessionStorage.clear()
  window.localStorage.clear()
})

afterAll(() => server.close())
