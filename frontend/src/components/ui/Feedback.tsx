import { AlertTriangle, Inbox, Loader2, RefreshCw } from 'lucide-react'
import type { ReactNode } from 'react'

import type { ApiError } from '../../lib/api/client'
import { cn } from '../../lib/cn'
import { Button } from './Button'

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn('shimmer rounded-lg', className)} aria-hidden="true" />
}

export function Spinner({ className, label }: { className?: string; label?: string }) {
  return (
    <span className="inline-flex items-center gap-2 text-sm text-ink-500" role="status">
      <Loader2 className={cn('size-4 animate-spin', className)} aria-hidden="true" />
      <span>{label ?? 'Loading…'}</span>
    </span>
  )
}

/** Full-page suspense fallback used by the lazy routes. */
export function PageLoader({ label }: { label: string }) {
  return (
    <div className="grid place-items-center py-24" role="status" aria-live="polite">
      <div className="flex flex-col items-center gap-3">
        <Loader2 className="size-6 animate-spin text-brand-600" aria-hidden="true" />
        <p className="text-sm text-ink-500">{label}…</p>
      </div>
    </div>
  )
}

export function EmptyState({
  title,
  description,
  icon,
  action,
}: {
  title: string
  description: string
  icon?: ReactNode
  action?: ReactNode
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 rounded-2xl border border-dashed border-line-strong bg-surface/60 px-6 py-14 text-center">
      <span className="grid size-11 place-items-center rounded-2xl bg-brand-50 text-brand-600">
        {icon ?? <Inbox className="size-5" aria-hidden="true" />}
      </span>
      <div className="max-w-md">
        <p className="text-sm font-semibold text-ink-900">{title}</p>
        <p className="mt-1 text-[13px] leading-relaxed text-ink-500">{description}</p>
      </div>
      {action}
    </div>
  )
}

/**
 * Errors that a retry cannot fix: the port is wrong, the model was never loaded, or a credential is
 * missing. Offering "Try again" for these just loops the user through the same failure.
 */
const NEEDS_REPAIR: Record<string, string> = {
  ENDPOINT_NOT_FOUND:
    'The frontend is reaching a service that does not expose this API. Check the Vite proxy target (VITE_API_PROXY_TARGET) and that the Airfare backend is the process on that port.',
  MODEL_UNAVAILABLE:
    'The API is running but the Phase 3 model is not loaded. Provision models/phase3/best_model.joblib and restart the backend; retrying this request will not help.',
  SERVICE_UNAVAILABLE:
    'A dependency is down. Check /ready for which one, then fix that dependency rather than retrying.',
  UNAUTHORIZED: 'Provide an API key under History → Access, then reload.',
}

export function ErrorState({
  error,
  onRetry,
  compact = false,
}: {
  error: ApiError
  onRetry?: () => void
  compact?: boolean
}) {
  return (
    <div
      role="alert"
      className={cn(
        'flex flex-col gap-3 rounded-xl border border-danger-600/20 bg-danger-50 px-5 py-4 text-sm',
        compact && 'py-3',
      )}
    >
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 size-4 shrink-0 text-danger-600" aria-hidden="true" />
        <div className="min-w-0">
          <p className="font-semibold text-ink-900 [overflow-wrap:anywhere]">{error.message}</p>
          <p className="mt-1 text-xs text-ink-500">
            <span className="font-mono">{error.code}</span>
            {error.status ? <> · HTTP {error.status}</> : null}
            {error.requestId ? <> · request {error.requestId.slice(0, 8)}</> : null}
          </p>
        </div>
      </div>
      {NEEDS_REPAIR[error.code] ? (
        <p className="text-xs leading-relaxed text-ink-700">{NEEDS_REPAIR[error.code]}</p>
      ) : onRetry ? (
        <div>
          <Button
            variant="secondary"
            size="sm"
            onClick={onRetry}
            icon={<RefreshCw className="size-3.5" aria-hidden="true" />}
          >
            Try again
          </Button>
        </div>
      ) : null}
    </div>
  )
}
