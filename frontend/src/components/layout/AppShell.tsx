import { Menu } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, Outlet, useLocation } from 'react-router-dom'

import { StatusPill } from './StatusPill'
import { Sidebar, SidebarDrawer } from './Sidebar'

export default function AppShell() {
  const [drawerOpen, setDrawerOpen] = useState(false)
  const location = useLocation()

  // Close the drawer whenever the route changes, and on Escape.
  useEffect(() => {
    setDrawerOpen(false)
  }, [location.pathname])

  useEffect(() => {
    if (!drawerOpen) return
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setDrawerOpen(false)
    }
    document.addEventListener('keydown', onKeyDown)
    document.body.style.overflow = 'hidden'
    return () => {
      document.removeEventListener('keydown', onKeyDown)
      document.body.style.overflow = ''
    }
  }, [drawerOpen])

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[248px_minmax(0,1fr)]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-[60] focus:rounded-lg focus:bg-brand-600 focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white"
      >
        Skip to content
      </a>

      <Sidebar />
      <SidebarDrawer open={drawerOpen} onClose={() => setDrawerOpen(false)} />

      <div className="flex min-h-dvh min-w-0 flex-col">
        <header className="sticky top-0 z-30 border-b border-line bg-surface/85 backdrop-blur">
          <div className="mx-auto flex h-16 w-full max-w-[1200px] items-center justify-between gap-3 px-4 sm:px-6">
            <div className="flex min-w-0 items-center gap-2">
              <button
                type="button"
                className="btn-ghost -ml-2 p-2 lg:hidden"
                onClick={() => setDrawerOpen(true)}
                aria-label="Open navigation"
                aria-expanded={drawerOpen}
                aria-controls="mobile-navigation"
              >
                <Menu className="size-5" aria-hidden="true" />
              </button>
              <p className="truncate text-sm font-medium text-ink-500 lg:hidden">
                Airfare Intelligence
              </p>
              <p className="hidden text-xs font-medium tracking-wide text-ink-400 uppercase lg:block">
                Domestic fare estimation · India
              </p>
            </div>
            <div className="flex items-center gap-2">
              <StatusPill />
              <Link to="/predict" className="btn-primary hidden px-3.5 py-2 text-[13px] sm:inline-flex">
                New estimate
              </Link>
            </div>
          </div>
        </header>

        <main
          id="main-content"
          tabIndex={-1}
          className="mx-auto w-full max-w-[1200px] flex-1 px-4 py-6 focus:outline-none sm:px-6 sm:py-8"
        >
          <Outlet />
        </main>

        <footer className="mt-auto border-t border-line bg-surface">
          <div className="mx-auto flex w-full max-w-[1200px] flex-col gap-1 px-4 py-5 text-[12px] text-ink-400 sm:flex-row sm:items-center sm:justify-between sm:px-6">
            <p>
              SIH 2026 · SIH26056 · Model estimates for research, not live airline quotations.
            </p>
            <p>
              <a className="hover:text-brand-700" href="/openapi.json" target="_blank" rel="noreferrer">
                OpenAPI
              </a>
              <span aria-hidden="true"> · </span>
              <a className="hover:text-brand-700" href="/health" target="_blank" rel="noreferrer">
                API health
              </a>
            </p>
          </div>
        </footer>
      </div>
    </div>
  )
}
