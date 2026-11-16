import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { api } from '../../lib/api/endpoints'
import type { HealthResponse } from '../../lib/api/types'
import { cn } from '../../lib/cn'

const POLL_MS = 60_000

/**
 * Live service indicator in the top bar. It reflects `/health` (which always answers while the API
 * process lives) and never invents a status when the request fails.
 */
export function StatusPill() {
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [offline, setOffline] = useState(false)

  const load = useCallback(async (signal: AbortSignal) => {
    try {
      const data = await api.health({ signal })
      if (signal.aborted) return
      setHealth(data)
      setOffline(false)
    } catch {
      if (!signal.aborted) setOffline(true)
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    void load(controller.signal)
    const timer = window.setInterval(() => {
      if (document.visibilityState === 'visible') void load(controller.signal)
    }, POLL_MS)
    return () => {
      controller.abort()
      window.clearInterval(timer)
    }
  }, [load])

  const degraded = health?.status === 'degraded'
  const tone = offline ? 'danger' : degraded ? 'warn' : 'success'
  const label = offline ? 'API offline' : degraded ? 'API degraded' : 'API online'

  return (
    <Link
      to="/status"
      className={cn(
        'inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium transition-colors',
        'hover:border-brand-300 hover:text-brand-700',
        tone === 'success' && 'border-line bg-surface text-ink-700',
        tone === 'warn' && 'border-warn-600/20 bg-warn-50 text-warn-600',
        tone === 'danger' && 'border-danger-600/20 bg-danger-50 text-danger-600',
      )}
      title="Open API status"
    >
      <span
        className={cn(
          'size-2 rounded-full',
          tone === 'success' && 'bg-success-600',
          tone === 'warn' && 'bg-warn-600',
          tone === 'danger' && 'bg-danger-600',
        )}
        aria-hidden="true"
      />
      {label}
    </Link>
  )
}
