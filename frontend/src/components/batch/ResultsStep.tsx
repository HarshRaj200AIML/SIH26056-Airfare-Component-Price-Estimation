import { Download, RefreshCw, Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import { ApiError } from '../../lib/api/client'
import { api } from '../../lib/api/endpoints'
import type { BatchResults, BatchRowStatus } from '../../lib/api/types'
import { saveBlob } from '../../lib/download'
import { formatDateTime, formatINR, formatINRPrecise, formatNumber } from '../../lib/format'
import { Alert } from '../ui/Alert'
import { Button } from '../ui/Button'
import { Card, CardHeader, StatCard } from '../ui/Card'
import { EmptyState, ErrorState, Skeleton } from '../ui/Feedback'
import { RowStatusBadge } from './status'

const PAGE_SIZE = 25

const SORT_OPTIONS = [
  { value: 'row_number', label: 'Row number' },
  { value: 'predicted_fare', label: 'Predicted fare' },
  { value: 'days_left', label: 'Days left' },
  { value: 'status', label: 'Status' },
  { value: 'airline', label: 'Airline' },
  { value: 'source_city', label: 'Origin' },
  { value: 'destination_city', label: 'Destination' },
  { value: 'cabin', label: 'Cabin' },
] as const

function stemOf(filename: string): string {
  const base = filename.replace(/\.[^.]+$/, '')
  return base.replace(/[^A-Za-z0-9._-]+/g, '_') || 'batch'
}

interface ResultsStepProps {
  jobId: string
  filename: string
  onReset: () => void
}

export function ResultsStep({ jobId, filename, onReset }: ResultsStepProps) {
  const [data, setData] = useState<BatchResults | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [loading, setLoading] = useState(true)
  const [queryInput, setQueryInput] = useState('')
  const [query, setQuery] = useState('')
  const [sort, setSort] = useState('row_number')
  const [order, setOrder] = useState<'asc' | 'desc'>('asc')
  const [offset, setOffset] = useState(0)
  const [exporting, setExporting] = useState<string | null>(null)
  const [nonce, setNonce] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError(null)
    api
      .batchResults(
        jobId,
        { limit: PAGE_SIZE, offset, query: query || undefined, sort, order },
        { signal: controller.signal },
      )
      .then((result) => setData(result))
      .catch((caught: unknown) => {
        if (controller.signal.aborted) return
        setError(caught instanceof ApiError ? caught : null)
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })
    return () => controller.abort()
  }, [jobId, offset, query, sort, order, nonce])

  const download = async (format: 'csv' | 'xlsx' | 'errors') => {
    setExporting(format)
    setError(null)
    try {
      const blob = await api.batchDownload(jobId, format)
      const suffix = format === 'errors' ? 'invalid_rows' : 'predictions'
      saveBlob(blob, `${stemOf(filename)}_${suffix}.${format === 'xlsx' ? 'xlsx' : 'csv'}`)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : null)
    } finally {
      setExporting(null)
    }
  }

  const summary = data?.summary ?? null
  const distribution = summary?.distribution ?? []
  const pageStart = data && data.items.length ? data.pagination.offset + 1 : 0
  const pageEnd = data ? data.pagination.offset + data.items.length : 0
  const total = data?.pagination.total ?? 0

  return (
    <div className="space-y-5">
      {summary?.stopped_at_time_limit ? (
        <Alert tone="warn" title="The processing time limit stopped this run">
          Rows after the limit are marked <em>prediction failed</em> with code
          PROCESSING_TIME_LIMIT. Nothing was estimated for them. Re-run with a smaller file or raise
          the server's configured limit.
        </Alert>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Rows predicted"
          value={formatNumber(summary?.predicted_rows)}
          hint={`of ${formatNumber(data?.validation.total_rows)} data rows`}
          tone="brand"
        />
        <StatCard
          label="Mean estimate"
          value={summary?.mean_fare != null ? formatINRPrecise(summary.mean_fare) : '—'}
          hint="Arithmetic mean of real estimates"
        />
        <StatCard
          label="Estimate range"
          value={
            summary?.min_fare != null && summary.max_fare != null
              ? `${formatINR(summary.min_fare)} – ${formatINR(summary.max_fare)}`
              : '—'
          }
          hint="Minimum and maximum prediction"
        />
        <StatCard
          label="Mean interval width"
          value={summary?.mean_interval_width != null ? formatINR(summary.mean_interval_width) : '—'}
          hint="Empirical error band, per cabin"
        />
      </div>

      {error ? <ErrorState error={error} onRetry={() => setNonce((value) => value + 1)} /> : null}

      {summary && summary.predicted_rows === 0 && !loading ? (
        <Alert tone="warn" title="No row could be predicted">
          Every row was invalid or failed. Check the validation reasons, correct the file, and upload
          it again.
        </Alert>
      ) : null}

      {distribution.length ? (
        <Card>
          <CardHeader
            title="Distribution of estimates"
            description="Computed only from rows the model actually predicted. Buckets are equal width across the observed range."
            actions={<span className="text-xs text-ink-500">{summary?.model_version}</span>}
          />
          <div className="card-pad pt-4">
            <div className="h-56 w-full" role="img" aria-label="Histogram of predicted fares">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={distribution} margin={{ top: 8, right: 8, bottom: 4, left: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--color-line)" vertical={false} />
                  <XAxis
                    dataKey="label"
                    tick={{ fontSize: 10 }}
                    tickFormatter={(value: unknown) => String(value ?? '').split('–')[0] ?? ''}
                    interval={0}
                  />
                  <YAxis allowDecimals={false} tick={{ fontSize: 10 }} width={32} />
                  <Tooltip
                    formatter={(value: unknown) => [`${value} rows`, 'Count']}
                    labelFormatter={(label: unknown) => String(label ?? '')}
                  />
                  <Bar dataKey="count" fill="var(--color-brand-500, #2563eb)" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </Card>
      ) : null}

      <Card>
        <CardHeader
          title="Predictions"
          description={data ? `Generated ${formatDateTime(data.generated_at)} · ${total} matching rows` : 'Loading…'}
          actions={
            <div className="flex flex-wrap items-center gap-2">
              <Button
                size="sm"
                variant="secondary"
                loading={exporting === 'csv'}
                onClick={() => download('csv')}
                icon={<Download className="size-3.5" aria-hidden="true" />}
              >
                CSV
              </Button>
              <Button
                size="sm"
                variant="secondary"
                loading={exporting === 'xlsx'}
                onClick={() => download('xlsx')}
                icon={<Download className="size-3.5" aria-hidden="true" />}
              >
                XLSX
              </Button>
              {data?.validation.invalid_rows ? (
                <Button
                  size="sm"
                  variant="ghost"
                  loading={exporting === 'errors'}
                  onClick={() => download('errors')}
                  icon={<Download className="size-3.5" aria-hidden="true" />}
                >
                  Invalid rows
                </Button>
              ) : null}
            </div>
          }
        />

        <div className="card-pad space-y-4 pt-5">
          <div className="flex flex-wrap items-end gap-3">
            <form
              className="flex min-w-0 flex-1 items-end gap-2"
              onSubmit={(event) => {
                event.preventDefault()
                setOffset(0)
                setQuery(queryInput.trim())
              }}
            >
              <label className="min-w-0 flex-1 text-[13px] font-medium text-ink-700">
                Search
                <input
                  type="search"
                  value={queryInput}
                  onChange={(event) => setQueryInput(event.target.value)}
                  placeholder="Row number, city, airline, status…"
                  className="input mt-1 w-full"
                />
              </label>
              <Button type="submit" variant="secondary" icon={<Search className="size-4" aria-hidden="true" />}>
                Search
              </Button>
            </form>

            <label className="text-[13px] font-medium text-ink-700">
              Sort by
              <select
                className="input mt-1"
                value={sort}
                onChange={(event) => {
                  setOffset(0)
                  setSort(event.target.value)
                }}
              >
                {SORT_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>

            <label className="text-[13px] font-medium text-ink-700">
              Direction
              <select
                className="input mt-1"
                value={order}
                onChange={(event) => {
                  setOffset(0)
                  setOrder(event.target.value === 'desc' ? 'desc' : 'asc')
                }}
              >
                <option value="asc">Ascending</option>
                <option value="desc">Descending</option>
              </select>
            </label>

            <Button
              variant="ghost"
              onClick={() => setNonce((value) => value + 1)}
              icon={<RefreshCw className="size-4" aria-hidden="true" />}
            >
              Refresh
            </Button>
          </div>

          {loading && !data ? (
            <div className="space-y-3" aria-busy="true">
              <Skeleton className="h-10" />
              <Skeleton className="h-10" />
              <Skeleton className="h-10" />
            </div>
          ) : !data || data.items.length === 0 ? (
            <EmptyState
              title="No rows match"
              description="Clear the search to see the full result set. Invalid rows are still available in the errors download."
            />
          ) : (
            <>
              <div className="overflow-x-auto rounded-xl border border-line">
                <table className="w-full min-w-[900px] text-left text-[13px]">
                  <thead className="bg-canvas text-[11px] tracking-wider text-ink-500 uppercase">
                    <tr>
                      <th scope="col" className="px-3 py-2 font-semibold">Row</th>
                      <th scope="col" className="px-3 py-2 font-semibold">Status</th>
                      <th scope="col" className="px-3 py-2 font-semibold">Airline</th>
                      <th scope="col" className="px-3 py-2 font-semibold">Route</th>
                      <th scope="col" className="px-3 py-2 font-semibold">Cabin</th>
                      <th scope="col" className="px-3 py-2 font-semibold">Days left</th>
                      <th scope="col" className="px-3 py-2 font-semibold">Estimate</th>
                      <th scope="col" className="px-3 py-2 font-semibold">Interval</th>
                      <th scope="col" className="px-3 py-2 font-semibold">Notes</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((row) => (
                      <tr key={row.row_number} className="border-t border-line align-top">
                        <td className="px-3 py-2 font-mono text-[12px]">{row.row_number}</td>
                        <td className="px-3 py-2"><RowStatusBadge status={row.status as BatchRowStatus} /></td>
                        <td className="px-3 py-2 text-ink-700">{row.inputs.airline || '—'}</td>
                        <td className="px-3 py-2 text-ink-700">
                          {row.inputs.source_city || '—'} → {row.inputs.destination_city || '—'}
                        </td>
                        <td className="px-3 py-2 text-ink-700">{row.inputs.cabin || '—'}</td>
                        <td className="px-3 py-2 tnum text-ink-700">{row.inputs.days_left || '—'}</td>
                        <td className="px-3 py-2 tnum font-medium text-ink-900">
                          {formatINRPrecise(row.predicted_fare)}
                        </td>
                        <td className="px-3 py-2 tnum text-ink-600">
                          {row.interval_lower != null && row.interval_upper != null
                            ? `${formatINR(row.interval_lower)} – ${formatINR(row.interval_upper)}`
                            : '—'}
                        </td>
                        <td className="px-3 py-2 text-[12px] text-ink-500">
                          {row.issues.length ? (
                            <ul className="space-y-1">
                              {row.issues.map((issue) => (
                                <li key={`${issue.code}-${issue.field ?? 'row'}`}>
                                  <span className="font-mono text-danger-600">{issue.code}</span>
                                </li>
                              ))}
                            </ul>
                          ) : row.warnings.length ? (
                            <span title={row.warnings.join(' ')}>{row.warnings.length} warning(s)</span>
                          ) : (
                            '—'
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 text-[13px] text-ink-500">
                <span>
                  Showing {pageStart}–{pageEnd} of {total}
                  {query ? ` matching “${query}”` : ''}
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={offset === 0}
                    onClick={() => setOffset((value) => Math.max(0, value - PAGE_SIZE))}
                  >
                    Previous
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={offset + PAGE_SIZE >= total}
                    onClick={() => setOffset((value) => value + PAGE_SIZE)}
                  >
                    Next
                  </Button>
                </div>
              </div>
            </>
          )}
        </div>
      </Card>

      <Alert tone="info" title="What these numbers are">
        {data?.disclaimer ?? 'Predictions are generated using the historical trained model.'}{' '}
        {data?.interval_note ?? 'Intervals are empirical error bands, not guaranteed fare ranges.'}
      </Alert>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <Button variant="secondary" onClick={onReset}>
          Upload another dataset
        </Button>
        <span className="text-xs text-ink-400">
          Job {jobId.slice(0, 8)} · held in memory only
        </span>
      </div>
    </div>
  )
}
