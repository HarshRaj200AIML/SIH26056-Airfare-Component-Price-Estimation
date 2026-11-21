import {
  ChevronLeft,
  ChevronRight,
  DatabaseZap,
  History,
  KeyRound,
  SearchX,
  TriangleAlert,
  X,
} from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'

import { Alert } from '../components/ui/Alert'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card, CardHeader } from '../components/ui/Card'
import { EmptyState, ErrorState, Skeleton } from '../components/ui/Feedback'
import { PageHeader } from '../components/ui/PageHeader'
import { useAsync } from '../hooks/useAsync'
import { getStoredApiKey, setStoredApiKey } from '../lib/api/client'
import { api } from '../lib/api/endpoints'
import type { PredictionRecord } from '../lib/api/types'
import {
  formatDateTime,
  formatINR,
  formatINRPrecise,
  formatRelative,
  stopLabel,
} from '../lib/format'
import { cn } from '../lib/cn'

const PAGE_SIZES = [10, 25, 50] as const

function readPositiveInt(value: string | null, fallback: number): number {
  const parsed = Number(value)
  return Number.isFinite(parsed) && parsed >= 0 ? Math.floor(parsed) : fallback
}

export default function HistoryPage() {
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()
  const { id } = useParams<{ id: string }>()
  const detailId = id ? Number(id) : null

  const limit = PAGE_SIZES.includes(readPositiveInt(params.get('limit'), 25) as 10 | 25 | 50)
    ? readPositiveInt(params.get('limit'), 25)
    : 25
  const offset = readPositiveInt(params.get('offset'), 0)

  const history = useAsync((signal) => api.history({ limit, offset }, { signal }), [limit, offset])
  const detail = useAsync(
    (signal) => api.historyItem(detailId as number, { signal }),
    [detailId],
    { enabled: detailId !== null && Number.isFinite(detailId) },
  )

  const total = history.data?.total ?? 0
  const items = history.data?.items ?? []
  const pageStart = total === 0 ? 0 : offset + 1
  const pageEnd = Math.min(offset + items.length, total)
  const canPrev = offset > 0
  const canNext = offset + limit < total

  const updateParams = (next: { limit?: number; offset?: number }) => {
    const merged = new URLSearchParams(params)
    merged.set('limit', String(next.limit ?? limit))
    merged.set('offset', String(next.offset ?? offset))
    setParams(merged, { replace: true })
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Audit trail"
        title="Prediction history"
        description="Every stored estimate, newest first. Records live in the backend database (PostgreSQL in deployment); this page only reads them."
        actions={
          <Button
            variant="secondary"
            onClick={history.reload}
            loading={history.loading}
            icon={<History className="size-4" aria-hidden="true" />}
          >
            Refresh
          </Button>
        }
      />

      <ApiKeyPanel onSaved={history.reload} />

      <Card className="overflow-hidden">
        <CardHeader
          title="Stored estimates"
          description={
            history.data ? `${pageStart}–${pageEnd} of ${total.toLocaleString('en-IN')} records` : 'Loading records…'
          }
          icon={<DatabaseZap className="size-4.5" aria-hidden="true" />}
          actions={
            <label className="flex items-center gap-2 text-xs text-ink-500">
              Page size
              <select
                className="input w-auto py-1.5 text-xs"
                value={limit}
                onChange={(event) => updateParams({ limit: Number(event.target.value), offset: 0 })}
                aria-label="Rows per page"
              >
                {PAGE_SIZES.map((size) => (
                  <option key={size} value={size}>
                    {size}
                  </option>
                ))}
              </select>
            </label>
          }
        />

        <div className="mt-4">
          {history.loading && !history.data ? (
            <div className="space-y-2 px-5 pb-5" aria-busy="true">
              {Array.from({ length: 5 }).map((_, index) => (
                <Skeleton key={index} className="h-12" />
              ))}
              <span className="sr-only">Loading prediction history…</span>
            </div>
          ) : history.error ? (
            <div className="px-5 pb-5">
              <ErrorState error={history.error} onRetry={history.reload} />
              {history.error.status === 503 ? (
                <p className="mt-3 text-xs leading-relaxed text-ink-500">
                  The API reports history as unavailable. In this deployment that usually means
                  persistence is disabled (<span className="font-mono">PERSISTENCE_ENABLED=false</span>)
                  or the database is unreachable.
                </p>
              ) : null}
            </div>
          ) : items.length === 0 ? (
            <div className="px-5 pb-6">
              <EmptyState
                title="No estimates recorded yet"
                description="Once an estimate is stored, it appears here with its interval and the model version that produced it."
                action={
                  <Link to="/predict" className="btn-primary mt-1">
                    Create the first estimate
                  </Link>
                }
              />
            </div>
          ) : (
            <>
              <div className="hidden overflow-x-auto md:block">
                <table className="w-full border-collapse">
                  <caption className="sr-only">Stored fare estimates, newest first</caption>
                  <thead>
                    <tr className="border-y border-line bg-canvas/60">
                      <th scope="col" className="table-head">Created</th>
                      <th scope="col" className="table-head">Route</th>
                      <th scope="col" className="table-head">Airline</th>
                      <th scope="col" className="table-head">Cabin</th>
                      <th scope="col" className="table-head text-right">Days left</th>
                      <th scope="col" className="table-head text-right">Fare</th>
                      <th scope="col" className="table-head text-right">Interval</th>
                      <th scope="col" className="table-head text-right">Latency</th>
                    </tr>
                  </thead>
                  <tbody>
                    {items.map((record) => (
                      <tr
                        key={record.id}
                        className={cn(
                          'border-b border-line/70 transition-colors hover:bg-brand-50/40',
                          detailId === record.id && 'bg-brand-50/60',
                        )}
                      >
                        <td className="table-cell whitespace-nowrap">
                          <Link
                            to={`/history/${record.id}`}
                            className="font-medium text-ink-900 hover:text-brand-700"
                            title={formatDateTime(record.created_at)}
                          >
                            {formatRelative(record.created_at)}
                          </Link>
                          <span className="block text-[11px] text-ink-400">#{record.id}</span>
                        </td>
                        <td className="table-cell whitespace-nowrap">
                          {record.source_city} → {record.destination_city}
                          <span className="block text-[11px] text-ink-400">{stopLabel(record.stops)}</span>
                        </td>
                        <td className="table-cell whitespace-nowrap">{record.airline}</td>
                        <td className="table-cell">
                          <Badge tone={record.cabin === 'Business' ? 'brand' : 'neutral'}>{record.cabin}</Badge>
                        </td>
                        <td className="table-cell tnum text-right">{record.days_left}</td>
                        <td className="table-cell tnum text-right font-semibold text-ink-900">
                          {formatINR(record.predicted_fare)}
                        </td>
                        <td className="table-cell tnum text-right text-xs text-ink-500">
                          {record.lower_bound !== null && record.upper_bound !== null
                            ? `${formatINR(record.lower_bound)} – ${formatINR(record.upper_bound)}`
                            : '—'}
                        </td>
                        <td className="table-cell tnum text-right text-xs text-ink-500">
                          {record.latency_ms !== null ? `${record.latency_ms.toFixed(0)} ms` : '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Mobile: compact cards instead of a horizontally scrolling table. */}
              <ul className="divide-y divide-line md:hidden">
                {items.map((record) => (
                  <li key={record.id}>
                    <Link to={`/history/${record.id}`} className="block px-5 py-4 hover:bg-brand-50/50">
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <p className="truncate text-sm font-medium text-ink-900">
                            {record.source_city} → {record.destination_city}
                          </p>
                          <p className="mt-0.5 text-xs text-ink-500">
                            {record.airline} · {record.cabin} · {stopLabel(record.stops)}
                          </p>
                          <p className="mt-1 text-[11px] text-ink-400">
                            {formatRelative(record.created_at)} · #{record.id}
                          </p>
                        </div>
                        <div className="text-right">
                          <p className="tnum text-sm font-semibold text-ink-900">
                            {formatINR(record.predicted_fare)}
                          </p>
                          <p className="tnum text-[11px] text-ink-500">{record.days_left} d left</p>
                        </div>
                      </div>
                    </Link>
                  </li>
                ))}
              </ul>

              <div className="flex flex-col gap-3 border-t border-line px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
                <p className="text-xs text-ink-500">
                  Showing {pageStart}–{pageEnd} of {total.toLocaleString('en-IN')}
                </p>
                <div className="flex gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={!canPrev}
                    onClick={() => updateParams({ offset: Math.max(0, offset - limit) })}
                    icon={<ChevronLeft className="size-4" aria-hidden="true" />}
                  >
                    Previous
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={!canNext}
                    onClick={() => updateParams({ offset: offset + limit })}
                  >
                    Next
                    <ChevronRight className="size-4" aria-hidden="true" />
                  </Button>
                </div>
              </div>
            </>
          )}
        </div>
      </Card>

      {detailId !== null ? (
        <DetailPanel
          id={detailId}
          record={detail.data}
          loading={detail.loading}
          error={detail.error}
          onClose={() => navigate('/history')}
          onRetry={detail.reload}
        />
      ) : null}
    </div>
  )
}

function ApiKeyPanel({ onSaved }: { onSaved: () => void }) {
  const [key, setKey] = useState(() => getStoredApiKey())
  const [saved, setSaved] = useState(false)
  const stored = getStoredApiKey()

  useEffect(() => {
    setSaved(false)
  }, [key])

  return (
    <details className="card overflow-hidden">
      <summary className="flex cursor-pointer items-center gap-2 px-5 py-4 text-sm font-medium text-ink-700 select-none sm:px-6">
        <KeyRound className="size-4 text-brand-600" aria-hidden="true" />
        History access
        {stored ? <Badge tone="success">key stored</Badge> : <Badge tone="neutral">no key</Badge>}
      </summary>
      <div className="border-t border-line px-5 py-4 sm:px-6">
        <label htmlFor="api-key" className="field-label">
          Shared API key (optional)
        </label>
        <div className="flex flex-col gap-2 sm:flex-row">
          <input
            id="api-key"
            type="password"
            autoComplete="off"
            className="input sm:max-w-md"
            placeholder="Only needed when the API sets API_KEY"
            value={key}
            onChange={(event) => setKey(event.target.value)}
            aria-describedby="api-key-hint"
          />
          <div className="flex gap-2">
            <Button
              variant="secondary"
              onClick={() => {
                setStoredApiKey(key.trim())
                setSaved(true)
                onSaved()
              }}
            >
              Save key
            </Button>
            {stored ? (
              <Button
                variant="ghost"
                onClick={() => {
                  setStoredApiKey('')
                  setKey('')
                  onSaved()
                }}
              >
                Remove
              </Button>
            ) : null}
          </div>
        </div>
        <p id="api-key-hint" className="field-hint max-w-2xl">
          The key is kept in this browser's local storage and sent as{' '}
          <span className="font-mono">X-API-Key</span> on history requests only. It is never bundled,
          logged or written to a file.
        </p>
        {saved ? <Alert tone="success" className="mt-3">Key saved for this browser.</Alert> : null}
        <Alert tone="info" className="mt-3" title="Single-tenant prototype">
          The backend has no user accounts: anyone holding the shared key sees the whole history. Do not
          reuse a personal secret here.
        </Alert>
      </div>
    </details>
  )
}

function DetailPanel({
  id,
  record,
  loading,
  error,
  onClose,
  onRetry,
}: {
  id: number
  record: PredictionRecord | null
  loading: boolean
  error: ReturnType<typeof useAsync<PredictionRecord>>['error']
  onClose: () => void
  onRetry: () => void
}) {
  const source = useMemo(() => record, [record])
  const panelRef = useRef<HTMLDivElement>(null)

  // A drawer is expected to close on Escape; without this the only exit was a mouse click, which
  // fails WCAG 2.1.1 keyboard operation for anything using the panel.
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', onKeyDown)
    panelRef.current?.focus()
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <button
        type="button"
        className="absolute inset-0 bg-ink-900/30"
        aria-label="Dismiss detail backdrop"
        onClick={onClose}
      />
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="history-detail-title"
        tabIndex={-1}
        className="relative flex h-full w-full max-w-md flex-col overflow-y-auto border-l border-line bg-surface shadow-2xl outline-none"
      >
        <div className="flex items-start justify-between gap-3 border-b border-line px-5 py-4">
          <div>
            <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">Record</p>
            <h2 id="history-detail-title" className="text-base font-semibold text-ink-900">
              Prediction #{id}
            </h2>
          </div>
          <button type="button" className="btn-ghost p-2" onClick={onClose} aria-label="Close detail">
            <X className="size-5" aria-hidden="true" />
          </button>
        </div>

        <div className="flex-1 px-5 py-5">
          {loading ? (
            <div className="space-y-3" aria-busy="true">
              <Skeleton className="h-24" />
              <Skeleton className="h-40" />
              <span className="sr-only">Loading record…</span>
            </div>
          ) : error?.status === 404 && error.code === 'NOT_FOUND' ? (
            // A missing record is an empty result, not a failure to retry: retrying the same id can
            // only 404 again, and a drawer that looks like a record panel would imply data exists.
            <EmptyState
              title={`Prediction #${id} is not in history`}
              description="The backend has no stored prediction with this id. It may have been deleted, or the link may point at a different deployment."
              icon={<SearchX className="size-5" aria-hidden="true" />}
              action={
                <Button variant="secondary" onClick={onClose}>
                  Back to history
                </Button>
              }
            />
          ) : error ? (
            <ErrorState error={error} onRetry={onRetry} />
          ) : source ? (
            <div className="space-y-5">
              <div className="rounded-xl border border-brand-200 bg-brand-50 p-4">
                <p className="text-[11px] font-semibold tracking-wider text-brand-700 uppercase">
                  Predicted fare
                </p>
                <p className="tnum mt-1 text-3xl font-semibold text-ink-900">
                  {formatINRPrecise(source.predicted_fare)}
                </p>
                <p className="tnum mt-1 text-xs text-ink-500">
                  {source.lower_bound !== null && source.upper_bound !== null
                    ? `${formatINRPrecise(source.lower_bound)} – ${formatINRPrecise(source.upper_bound)}`
                    : 'No interval stored'}
                </p>
              </div>

              <dl className="grid grid-cols-2 gap-4 text-sm">
                <Item label="Route" value={`${source.source_city} → ${source.destination_city}`} />
                <Item label="Airline" value={source.airline} />
                <Item label="Cabin" value={source.cabin} />
                <Item label="Stops" value={stopLabel(source.stops)} />
                <Item label="Duration" value={`${source.duration_hours} h`} />
                <Item label="Days left" value={`${source.days_left}`} />
                <Item label="Model" value={source.model_version} />
                <Item label="Latency" value={source.latency_ms !== null ? `${source.latency_ms.toFixed(1)} ms` : '—'} />
                <Item label="Created" value={formatDateTime(source.created_at)} />
                <Item label="Request" value={source.request_id.slice(0, 12)} mono />
              </dl>

              <Alert tone="warn" title="Only the stored prediction is shown">
                <span className="flex gap-2">
                  <TriangleAlert className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
                  Explanation values are not stored with history records, so they are not reconstructed
                  here. Re-run the same inputs to get a fresh explanation.
                </span>
              </Alert>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  )
}

function Item({ label, value, mono = false }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="min-w-0">
      <dt className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">{label}</dt>
      <dd className={cn('mt-0.5 truncate text-ink-900', mono && 'font-mono text-xs')} title={value}>
        {value}
      </dd>
    </div>
  )
}
