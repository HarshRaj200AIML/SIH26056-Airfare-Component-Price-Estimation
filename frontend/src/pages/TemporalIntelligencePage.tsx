import {
  AlertTriangle,
  CalendarRange,
  ChartColumn,
  Database,
  FlaskConical,
  Info,
  Plane,
  Route as RouteIcon,
  Search,
  ShieldAlert,
  TrendingUp,
} from 'lucide-react'
import { useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import { Badge } from '../components/ui/Badge'
import { Card, CardBody, CardHeader, StatCard } from '../components/ui/Card'
import { EmptyState, ErrorState, Skeleton } from '../components/ui/Feedback'
import { PageHeader } from '../components/ui/PageHeader'
import { useAsync } from '../hooks/useAsync'
import { api } from '../lib/api/endpoints'
import type {
  TemporalAirlineRow,
  TemporalDistributionRow,
  TemporalExperiment,
  TemporalRouteRow,
} from '../lib/api/types'
import { formatINR, formatNumber, formatPercent } from '../lib/format'

const BRAND = '#0b62d6'
const MUTED = '#94a3b8'
const MEDIAN = '#0b62d6'
const RANGE = '#7c3aed'
const AXIS = { fontSize: 11, fill: '#64748b' }

const ROUTE_SORTS = [
  { key: 'mae', label: 'Model MAE (highest)' },
  { key: 'n', label: 'Observations (most)' },
  { key: 'median', label: 'Median fare (highest)' },
  { key: 'route', label: 'Route (A–Z)' },
] as const

const COMPARISON_LABELS: Record<string, string> = {
  lower_historical_median: 'Lower recorded median',
  higher_historical_median: 'Higher recorded median',
  similar_historical_distribution: 'Similar recorded distribution',
  insufficient_evidence: 'Insufficient evidence',
  mixed_by_cabin: 'Mixed by cabin',
}

function SectionSkeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-3" role="status" aria-label="Loading evidence">
      {Array.from({ length: rows }).map((_, index) => (
        <Skeleton key={index} className="h-16 w-full" />
      ))}
    </div>
  )
}

function MetricTable({ rows, dimension }: { rows: TemporalDistributionRow[]; dimension: 'stops' | 'duration_bucket' }) {
  return (
    <div className="max-h-[280px] overflow-auto">
      <table className="w-full min-w-[520px] text-sm">
        <caption className="sr-only">Recorded fares by {dimension.replace('_', ' ')}</caption>
        <thead className="sticky top-0 bg-surface">
          <tr className="border-b border-line text-left text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
            <th scope="col" className="py-2 pr-3">Group</th>
            <th scope="col" className="py-2 pr-3 text-right">Observations</th>
            <th scope="col" className="py-2 pr-3 text-right">Median</th>
            <th scope="col" className="py-2 pr-3 text-right">P25–P75</th>
            <th scope="col" className="py-2 text-right">Outliers</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row[dimension] ?? row.stops} className="border-b border-line/60">
              <td className="py-2 pr-3 text-ink-900">{row[dimension] ?? row.stops}</td>
              <td className="tnum py-2 pr-3 text-right text-ink-700">{formatNumber(row.n)}</td>
              <td className="tnum py-2 pr-3 text-right text-ink-900">{formatINR(row.median)}</td>
              <td className="tnum py-2 pr-3 text-right text-ink-500">
                {formatINR(row.p25)} – {formatINR(row.p75)}
              </td>
              <td className="tnum py-2 text-right text-ink-500">
                {formatNumber(row.outlier_count)} ({formatPercent(row.outlier_pct)})
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function TemporalIntelligencePage() {
  const [cabin, setCabin] = useState('')
  const [airline, setAirline] = useState('')
  const [search, setSearch] = useState('')
  const [routeSort, setRouteSort] = useState<string>('mae')
  const [selectedRoute, setSelectedRoute] = useState<TemporalRouteRow | null>(null)

  const overview = useAsync((signal) => api.temporalOverview({ signal }), [])
  const limitations = useAsync((signal) => api.temporalDataLimitations({ signal }), [])
  const distribution = useAsync(
    (signal) => api.temporalFareDistribution(cabin || undefined, { signal }),
    [cabin],
  )
  const windows = useAsync(
    (signal) =>
      api.temporalBookingWindows(
        { cabin: cabin || undefined, airline: airline || undefined },
        { signal },
      ),
    [cabin, airline],
  )
  const routes = useAsync(
    (signal) =>
      api.temporalRoutes(
        { search: search.trim() || undefined, sort: routeSort, order: 'desc', limit: 50 },
        { signal },
      ),
    [search, routeSort],
  )
  const airlines = useAsync(
    (signal) => api.temporalAirlines({ cabin: cabin || undefined, sort: 'n' }, { signal }),
    [cabin],
  )
  const research = useAsync((signal) => api.temporalForecastResearch({ signal }), [])

  const cabinOptions = distribution.data?.by_cabin.map((row) => row.cabin ?? '') ?? []
  const airlineOptions = distribution.data?.by_airline.map((row) => row.airline ?? '') ?? []
  const windowPoints = windows.data?.buckets.map((bucket) => ({
    bucket: bucket.bucket,
    median: bucket.median,
    p25: bucket.p25,
    p75: bucket.p75,
    n: bucket.n,
  })) ?? []

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Phase 26 · historical intelligence"
        title="Temporal intelligence"
        description="Descriptive analysis of recorded fares by booking window, route, airline and cabin. days_left is a booking window, not a date, so these views never claim calendar seasonality or a future fare movement."
      />

      {/* A. Overview */}
      <section aria-labelledby="overview-heading" className="space-y-4">
        <h2 id="overview-heading" className="sr-only">Dataset overview</h2>
        {overview.loading ? (
          <SectionSkeleton rows={2} />
        ) : overview.error ? (
          <ErrorState error={overview.error} onRetry={overview.reload} />
        ) : overview.data ? (
          <>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard
                label="Recorded observations"
                value={formatNumber(overview.data.dataset.rows)}
                hint={`${formatNumber(overview.data.dataset.rows_rejected)} rejected · ${overview.data.dataset.rows_accepted === overview.data.dataset.rows ? 'no rows deleted' : 'see data quality'}`}
                icon={<Database className="size-4.5" />}
                tone="brand"
              />
              <StatCard
                label="Directional routes"
                value={formatNumber(overview.data.coverage.routes)}
                hint="Historical medians, not current prices"
                icon={<RouteIcon className="size-4.5" />}
              />
              <StatCard
                label="Airlines & cabins"
                value={`${overview.data.coverage.airlines} · ${overview.data.coverage.cabins}`}
                hint="Cabin mix differs between carriers"
                icon={<Plane className="size-4.5" />}
              />
              <StatCard
                label="Booking window"
                value={`${overview.data.coverage.days_left_min}–${overview.data.coverage.days_left_max} days`}
                hint={`${overview.data.coverage.booking_window_buckets} documented buckets`}
                icon={<CalendarRange className="size-4.5" />}
              />
            </div>
            <div className="flex flex-wrap items-center gap-2 text-[13px] text-ink-500">
              <Badge tone="warn">
                {overview.data.capability.true_time_series_forecasting === 'NOT_SUPPORTED'
                  ? 'Chronological forecasting not supported'
                  : 'Read-only evidence'}
              </Badge>
              <Badge tone="neutral">{overview.data.evidence_version}</Badge>
              <span>
                Active model: {overview.data.active_model.estimator ?? 'Random Forest'} ·{' '}
                {overview.data.active_model.version ?? 'phase3'} · hash{' '}
                {overview.data.active_model.sha256_matches === false ? 'MISMATCH' : 'verified'}
              </span>
            </div>
          </>
        ) : null}
      </section>

      {/* B. Historical fare distribution */}
      <Card>
        <CardHeader
          title="Historical fare distribution"
          description="Recorded fares only. Outliers are counted and also reported with a trimmed summary; no row is removed."
          icon={<ChartColumn className="size-4.5" aria-hidden="true" />}
        />
        <CardBody className="space-y-5">
          <div className="flex flex-wrap items-center gap-3">
            <label className="flex items-center gap-2 text-[13px] text-ink-600">
              <span>Cabin</span>
              <select
                className="input py-1.5"
                value={cabin}
                onChange={(event) => {
                  setCabin(event.target.value)
                  setAirline('')
                }}
                aria-label="Filter historical distribution by cabin"
              >
                <option value="">All cabins</option>
                {cabinOptions.map((option) => (
                  <option key={option} value={option}>{option}</option>
                ))}
              </select>
            </label>
          </div>
          {distribution.loading ? (
            <SectionSkeleton rows={2} />
          ) : distribution.error ? (
            <ErrorState error={distribution.error} onRetry={distribution.reload} compact />
          ) : distribution.data ? (
            <>
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <div className="rounded-xl border border-line bg-surface/60 p-4">
                  <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">Median</p>
                  <p className="tnum mt-1 text-xl font-semibold text-ink-900">
                    {formatINR(distribution.data.overall.median)}
                  </p>
                  <p className="mt-1 text-xs text-ink-500">
                    n = {formatNumber(distribution.data.overall.n)} · trimmed median{' '}
                    {formatINR(distribution.data.overall.trimmed_median)}
                  </p>
                </div>
                <div className="rounded-xl border border-line bg-surface/60 p-4">
                  <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">P25–P75</p>
                  <p className="tnum mt-1 text-xl font-semibold text-ink-900">
                    {formatINR(distribution.data.overall.p25)} – {formatINR(distribution.data.overall.p75)}
                  </p>
                  <p className="mt-1 text-xs text-ink-500">IQR {formatINR(distribution.data.overall.iqr)}</p>
                </div>
                <div className="rounded-xl border border-line bg-surface/60 p-4">
                  <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">Mean / std</p>
                  <p className="tnum mt-1 text-xl font-semibold text-ink-900">
                    {formatINR(distribution.data.overall.mean)}
                  </p>
                  <p className="mt-1 text-xs text-ink-500">sample σ {formatINR(distribution.data.overall.std)}</p>
                </div>
                <div className="rounded-xl border border-line bg-surface/60 p-4">
                  <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">IQR outliers</p>
                  <p className="tnum mt-1 text-xl font-semibold text-ink-900">
                    {formatNumber(distribution.data.overall.outlier_count)}
                  </p>
                  <p className="mt-1 text-xs text-ink-500">
                    {formatPercent(distribution.data.overall.outlier_pct)} of recorded rows, reported not removed
                  </p>
                </div>
              </div>

              <div className="grid gap-6 lg:grid-cols-2">
                <div className="min-w-0">
                  <h3 className="text-sm font-semibold text-ink-900">Median fare by cabin</h3>
                  <div className="mt-2 h-[220px]">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={distribution.data.by_cabin}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="cabin" tick={AXIS} />
                        <YAxis tick={AXIS} tickFormatter={(value: number) => `₹${Math.round(value / 1000)}k`} />
                        <Tooltip formatter={(value: unknown) => formatINR(Number(value))} />
                        <Bar dataKey="median" name="Median fare" fill={BRAND} radius={[6, 6, 0, 0]}>
                          {distribution.data.by_cabin.map((row) => (
                            <Cell key={row.cabin} fill={row.cabin === 'Business' ? '#b45309' : BRAND} />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
                <div className="min-w-0">
                  <h3 className="text-sm font-semibold text-ink-900">Median fare by airline</h3>
                  <div className="mt-2 h-[220px]">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={distribution.data.by_airline}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="airline" tick={AXIS} interval={0} angle={-20} textAnchor="end" height={50} />
                        <YAxis tick={AXIS} tickFormatter={(value: number) => `₹${Math.round(value / 1000)}k`} />
                        <Tooltip formatter={(value: unknown) => formatINR(Number(value))} />
                        <Bar dataKey="median" name="Median fare" fill={MUTED} radius={[6, 6, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>

              <div className="grid gap-6 lg:grid-cols-2">
                <div className="min-w-0">
                  <h3 className="mb-2 text-sm font-semibold text-ink-900">By stops</h3>
                  <MetricTable rows={distribution.data.by_stops} dimension="stops" />
                </div>
                <div className="min-w-0">
                  <h3 className="mb-2 text-sm font-semibold text-ink-900">By flight duration</h3>
                  <MetricTable rows={distribution.data.by_duration} dimension="duration_bucket" />
                </div>
              </div>
              <p className="text-xs text-ink-500">{distribution.data.note}</p>
            </>
          ) : null}
        </CardBody>
      </Card>

      {/* C. Booking window intelligence */}
      <Card>
        <CardHeader
          title="Booking-window intelligence"
          description="Medians and spreads per days_left bucket. Buckets are different groups of recorded flights, not one itinerary observed over time."
          icon={<TrendingUp className="size-4.5" aria-hidden="true" />}
        />
        <CardBody className="space-y-5">
          <div className="flex flex-wrap items-center gap-3 text-[13px] text-ink-600">
            <label className="flex items-center gap-2">
              <span>Cabin</span>
              <select
                className="input py-1.5"
                value={cabin}
                onChange={(event) => {
                  setCabin(event.target.value)
                  setAirline('')
                }}
                aria-label="Booking-window cabin filter"
              >
                <option value="">All cabins</option>
                {cabinOptions.map((option) => (
                  <option key={option} value={option}>{option}</option>
                ))}
              </select>
            </label>
            <label className="flex items-center gap-2">
              <span>Airline</span>
              <select
                className="input py-1.5"
                value={airline}
                onChange={(event) => {
                  setAirline(event.target.value)
                  setCabin('')
                }}
                aria-label="Booking-window airline filter"
              >
                <option value="">All airlines</option>
                {airlineOptions.map((option) => (
                  <option key={option} value={option}>{option}</option>
                ))}
              </select>
            </label>
          </div>
          {windows.loading ? (
            <SectionSkeleton rows={2} />
          ) : windows.error ? (
            <ErrorState error={windows.error} onRetry={windows.reload} compact />
          ) : windows.data ? (
            <>
              <div className="h-[300px] min-w-0">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={windowPoints} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="bucket" tick={AXIS} />
                    <YAxis yAxisId="fare" tick={AXIS} tickFormatter={(value: number) => `₹${Math.round(value / 1000)}k`} />
                    <YAxis yAxisId="count" orientation="right" tick={AXIS} />
                    <Tooltip formatter={(value: unknown, name: unknown) =>
                      name === 'Observations' ? formatNumber(Number(value)) : formatINR(Number(value))
                    } />
                    <Legend />
                    <Bar yAxisId="count" dataKey="n" name="Observations" fill="#e2e8f0" radius={[4, 4, 0, 0]} />
                    <Line yAxisId="fare" type="monotone" dataKey="p25" name="P25" stroke={RANGE} strokeDasharray="4 4" dot={false} />
                    <Line yAxisId="fare" type="monotone" dataKey="median" name="Median" stroke={MEDIAN} strokeWidth={2.5} />
                    <Line yAxisId="fare" type="monotone" dataKey="p75" name="P75" stroke={RANGE} strokeDasharray="4 4" dot={false} />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>

              <div className="max-h-[360px] overflow-auto">
                <table className="w-full min-w-[720px] text-sm">
                  <caption className="sr-only">Recorded fare statistics per booking-window bucket</caption>
                  <thead className="sticky top-0 bg-surface">
                    <tr className="border-b border-line text-left text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
                      <th scope="col" className="py-2 pr-3">Window</th>
                      <th scope="col" className="py-2 pr-3 text-right">Observations</th>
                      <th scope="col" className="py-2 pr-3 text-right">Median</th>
                      <th scope="col" className="py-2 pr-3 text-right">P25–P75</th>
                      <th scope="col" className="py-2 pr-3 text-right">Std</th>
                      <th scope="col" className="py-2 text-right">Evidence</th>
                    </tr>
                  </thead>
                  <tbody>
                    {windows.data.buckets.map((bucket) => (
                      <tr key={bucket.bucket} className="border-b border-line/60">
                        <td className="py-2 pr-3 text-ink-900">{bucket.label}</td>
                        <td className="tnum py-2 pr-3 text-right text-ink-700">{formatNumber(bucket.n)}</td>
                        <td className="tnum py-2 pr-3 text-right text-ink-900">{formatINR(bucket.median)}</td>
                        <td className="tnum py-2 pr-3 text-right text-ink-500">
                          {formatINR(bucket.p25)} – {formatINR(bucket.p75)}
                        </td>
                        <td className="tnum py-2 pr-3 text-right text-ink-500">{formatINR(bucket.std)}</td>
                        <td className="py-2 text-right">
                          <Badge tone={bucket.insufficient ? 'warn' : 'neutral'}>
                            {bucket.n === 0 ? 'no rows' : bucket.insufficient ? 'insufficient' : `${formatNumber(bucket.n)} rows`}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="rounded-xl border border-line bg-surface/60 p-4 text-[13px] leading-relaxed text-ink-600">
                <p className="font-semibold text-ink-900">{windows.data.summary.interpretation}</p>
                <p className="mt-1">
                  Lowest recorded median: {windows.data.summary.lowest_median_bucket ?? '—'} ({formatINR(windows.data.summary.lowest_median_inr)}) ·
                  highest: {windows.data.summary.highest_median_bucket ?? '—'} ({formatINR(windows.data.summary.highest_median_inr)}).
                  Observed range {windows.data.observed_range.min ?? '—'}–{windows.data.observed_range.max ?? '—'} days.
                </p>
              </div>
            </>
          ) : null}
        </CardBody>
      </Card>

      {/* D. Route intelligence */}
      <Card>
        <CardHeader
          title="Route intelligence"
          description="Recorded distribution per directional route with sample sufficiency and the Phase 25 reliability disclosure."
          icon={<RouteIcon className="size-4.5" aria-hidden="true" />}
        />
        <CardBody className="space-y-4">
          <div className="flex flex-wrap items-center gap-3">
            <label className="flex items-center gap-2 text-[13px] text-ink-600">
              <Search className="size-4" aria-hidden="true" />
              <span className="sr-only">Search routes</span>
              <input
                className="input py-1.5"
                placeholder="Search route"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
              />
            </label>
            <label className="flex items-center gap-2 text-[13px] text-ink-600">
              <span className="sr-only">Sort routes</span>
              <select
                className="input py-1.5"
                value={routeSort}
                onChange={(event) => setRouteSort(event.target.value)}
                aria-label="Sort routes"
              >
                {ROUTE_SORTS.map((option) => (
                  <option key={option.key} value={option.key}>{option.label}</option>
                ))}
              </select>
            </label>
          </div>
          {routes.loading ? (
            <SectionSkeleton rows={3} />
          ) : routes.error ? (
            <ErrorState error={routes.error} onRetry={routes.reload} compact />
          ) : routes.data && routes.data.items.length === 0 ? (
            <EmptyState
              title="No route matches this search"
              description="Clear the search to see the recorded directional routes. Route medians are historical, not bookable prices."
              icon={<RouteIcon className="size-5" aria-hidden="true" />}
            />
          ) : routes.data ? (
            <>
              <div className="max-h-[420px] overflow-auto">
                <table className="w-full min-w-[820px] text-sm">
                  <caption className="sr-only">Recorded fare statistics by directional route</caption>
                  <thead className="sticky top-0 bg-surface">
                    <tr className="border-b border-line text-left text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
                      <th scope="col" className="py-2 pr-3">Route</th>
                      <th scope="col" className="py-2 pr-3 text-right">Observations</th>
                      <th scope="col" className="py-2 pr-3 text-right">Median</th>
                      <th scope="col" className="py-2 pr-3 text-right">P25–P75</th>
                      <th scope="col" className="py-2 pr-3 text-right">Model MAE</th>
                      <th scope="col" className="py-2 pr-3">Reliability</th>
                      <th scope="col" className="py-2 text-right">Detail</th>
                    </tr>
                  </thead>
                  <tbody>
                    {routes.data.items.map((route) => (
                      <tr key={route.route_id} className="border-b border-line/60">
                        <td className="py-2 pr-3 text-ink-900">{route.route_id}</td>
                        <td className="tnum py-2 pr-3 text-right text-ink-700">
                          {formatNumber(route.n)}
                          {route.insufficient ? (
                            <Badge tone="warn" className="ml-2">thin</Badge>
                          ) : null}
                        </td>
                        <td className="tnum py-2 pr-3 text-right text-ink-900">{formatINR(route.median)}</td>
                        <td className="tnum py-2 pr-3 text-right text-ink-500">
                          {formatINR(route.p25)} – {formatINR(route.p75)}
                        </td>
                        <td className="tnum py-2 pr-3 text-right text-ink-500">
                          {route.reliability?.mae == null ? '—' : formatINR(route.reliability.mae)}
                        </td>
                        <td className="py-2 pr-3">
                          {route.reliability?.category ? (
                            <Badge tone={route.reliability.category === 'LOW' ? 'danger' : route.reliability.category === 'MODERATE' ? 'warn' : 'success'}>
                              {route.reliability.category}
                            </Badge>
                          ) : (
                            <Badge tone="neutral">no evaluation</Badge>
                          )}
                        </td>
                        <td className="py-2 text-right">
                          <button
                            type="button"
                            className="text-[13px] font-medium text-brand-700 hover:underline"
                            onClick={() => setSelectedRoute(route)}
                            aria-label={`Show booking-window detail for ${route.route_id}`}
                          >
                            View
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="text-xs text-ink-500">{routes.data.note}</p>

              {selectedRoute ? (
                <div className="rounded-xl border border-brand-200 bg-brand-50/40 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold text-ink-900">
                      {selectedRoute.route_id} · recorded booking-window medians
                    </h3>
                    <button
                      type="button"
                      className="text-[13px] font-medium text-brand-700 hover:underline"
                      onClick={() => setSelectedRoute(null)}
                    >
                      Close
                    </button>
                  </div>
                  <div className="mt-3 grid gap-2 text-[13px] sm:grid-cols-2 lg:grid-cols-4">
                    {selectedRoute.booking_window.filter((point) => point.n > 0).map((point) => (
                      <div key={point.bucket} className="rounded-lg border border-line bg-surface p-3">
                        <p className="text-ink-500">{point.bucket} days</p>
                        <p className="tnum font-semibold text-ink-900">{formatINR(point.median)}</p>
                        <p className="text-xs text-ink-500">n = {formatNumber(point.n)}</p>
                      </div>
                    ))}
                  </div>
                  {selectedRoute.reliability?.category === 'LOW' ? (
                    <p className="mt-3 flex items-start gap-2 text-[13px] text-warn-700">
                      <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
                      Phase 25 marks this segment LOW reliability: its test-split error is materially
                      higher than the corpus and its interval coverage is weak. Treat the recorded
                      statistics as descriptive only.
                    </p>
                  ) : null}
                </div>
              ) : null}
            </>
          ) : null}
        </CardBody>
      </Card>

      {/* E. Airline intelligence */}
      <Card>
        <CardHeader
          title="Airline intelligence"
          description="Recorded distribution by airline, with cabin breakdown. Comparison labels are descriptive and never a claim that a carrier is cheaper in general."
          icon={<Plane className="size-4.5" aria-hidden="true" />}
        />
        <CardBody>
          {airlines.loading ? (
            <SectionSkeleton rows={2} />
          ) : airlines.error ? (
            <ErrorState error={airlines.error} onRetry={airlines.reload} compact />
          ) : airlines.data ? (
            <>
              <div className="max-h-[360px] overflow-auto">
                <table className="w-full min-w-[780px] text-sm">
                  <caption className="sr-only">Recorded fare statistics by airline</caption>
                  <thead className="sticky top-0 bg-surface">
                    <tr className="border-b border-line text-left text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
                      <th scope="col" className="py-2 pr-3">Airline</th>
                      <th scope="col" className="py-2 pr-3 text-right">Observations</th>
                      <th scope="col" className="py-2 pr-3 text-right">Median</th>
                      <th scope="col" className="py-2 pr-3 text-right">P25–P75</th>
                      <th scope="col" className="py-2 pr-3 text-right">Routes</th>
                      <th scope="col" className="py-2">Cabin mix</th>
                      <th scope="col" className="py-2">Comparison</th>
                    </tr>
                  </thead>
                  <tbody>
                    {airlines.data.items.map((row: TemporalAirlineRow) => (
                      <tr key={row.airline} className="border-b border-line/60">
                        <td className="py-2 pr-3 text-ink-900">{row.airline}</td>
                        <td className="tnum py-2 pr-3 text-right text-ink-700">{formatNumber(row.n)}</td>
                        <td className="tnum py-2 pr-3 text-right text-ink-900">{formatINR(row.median)}</td>
                        <td className="tnum py-2 pr-3 text-right text-ink-500">
                          {formatINR(row.p25)} – {formatINR(row.p75)}
                        </td>
                        <td className="tnum py-2 pr-3 text-right text-ink-700">{row.routes_served}</td>
                        <td className="py-2 text-[12px] text-ink-500">
                          {row.cabins.map((entry) => `${entry.cabin}: ${formatNumber(entry.n)}`).join(' · ')}
                        </td>
                        <td className="py-2">
                          <Badge tone={row.comparison === 'insufficient_evidence' ? 'warn' : 'neutral'}>
                            {COMPARISON_LABELS[row.comparison] ?? row.comparison}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="mt-2 text-xs text-ink-500">{airlines.data.comparison_note}</p>
            </>
          ) : null}
        </CardBody>
      </Card>

      {/* F. Experimental forecast research */}
      <Card>
        <CardHeader
          title="Experimental forecast research"
          description="Isolated research artifacts. The Phase 3 Random Forest remains the only model that serves predictions."
          icon={<FlaskConical className="size-4.5" aria-hidden="true" />}
          actions={<Badge tone="warn">Not active</Badge>}
        />
        <CardBody className="space-y-4">
          {research.loading ? (
            <SectionSkeleton rows={2} />
          ) : research.error ? (
            <ErrorState error={research.error} onRetry={research.reload} compact />
          ) : research.data ? (
            <>
              <div className="rounded-xl border border-warn-600/20 bg-warn-50 p-4 text-[13px] leading-relaxed text-ink-700">
                <p className="font-semibold text-ink-900 [overflow-wrap:anywhere]">
                  {research.data.capability.code}
                </p>
                <p className="mt-1">{research.data.target}.</p>
                <ul className="mt-2 list-disc space-y-1 pl-5">
                  {research.data.why_no_time_series.map((reason) => (
                    <li key={reason}>{reason}</li>
                  ))}
                </ul>
              </div>

              <div className="max-h-[340px] overflow-auto">
                <table className="w-full min-w-[860px] text-sm">
                  <caption className="sr-only">Phase 26 experiments, all experimental and not active</caption>
                  <thead className="sticky top-0 bg-surface">
                    <tr className="border-b border-line text-left text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
                      <th scope="col" className="py-2 pr-3">Model</th>
                      <th scope="col" className="py-2 pr-3">Status</th>
                      <th scope="col" className="py-2 pr-3 text-right">Validation MAE</th>
                      <th scope="col" className="py-2 pr-3 text-right">Test MAE</th>
                      <th scope="col" className="py-2 pr-3 text-right">Δ vs active</th>
                      <th scope="col" className="py-2">Limitation</th>
                    </tr>
                  </thead>
                  <tbody>
                    {research.data.experiments.map((row: TemporalExperiment) => (
                      <tr key={row.experiment_id} className="border-b border-line/60">
                        <td className="py-2 pr-3 text-ink-900">{row.model_name}</td>
                        <td className="py-2 pr-3">
                          <Badge tone={row.status === 'reference' ? 'success' : 'warn'}>
                            {row.status === 'reference' ? 'Active reference' : 'Experimental'}
                          </Badge>
                        </td>
                        <td className="tnum py-2 pr-3 text-right text-ink-700">
                          {row.validation?.mae == null ? '—' : formatINR(row.validation.mae)}
                        </td>
                        <td className="tnum py-2 pr-3 text-right text-ink-700">
                          {row.test?.mae == null ? '—' : formatINR(row.test.mae)}
                        </td>
                        <td className="tnum py-2 pr-3 text-right text-ink-500">
                          {row.test_delta_vs_active_mae == null && row.validation_delta_vs_active_mae == null
                            ? '—'
                            : formatINR(Math.round((row.test_delta_vs_active_mae ?? row.validation_delta_vs_active_mae ?? 0) * 100) / 100)}
                        </td>
                        <td className="max-w-[280px] py-2 text-[12px] text-ink-500 [overflow-wrap:anywhere]">
                          {row.limitations ?? '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {research.data.calibration.levels ? (
                <div className="grid gap-3 sm:grid-cols-2">
                  {Object.entries(research.data.calibration.levels).map(([level, block]) => (
                    <div key={level} className="rounded-xl border border-line bg-surface/60 p-4 text-[13px]">
                      <p className="font-semibold text-ink-900">{level}% conformal band (new experiment)</p>
                      <p className="tnum mt-1 text-ink-700">± {formatINR(block.half_width_inr)}</p>
                      <p className="mt-1 text-xs text-ink-500">
                        Empirical coverage {formatPercent(block.coverage_pct)} on {formatNumber(block.evaluation_rows)} test rows,
                        calibrated on {formatNumber(block.calibration_rows)} validation rows.
                      </p>
                    </div>
                  ))}
                </div>
              ) : null}

              <p className="text-xs text-ink-500">{research.data.active_model_note}</p>
            </>
          ) : null}
        </CardBody>
      </Card>

      {/* G. Data limitations */}
      <Card>
        <CardHeader
          title="Data limitations"
          description="What this dashboard can and cannot support."
          icon={<ShieldAlert className="size-4.5" aria-hidden="true" />}
        />
        <CardBody className="space-y-3">
          {limitations.loading ? (
            <SectionSkeleton rows={1} />
          ) : limitations.error ? (
            <ErrorState error={limitations.error} onRetry={limitations.reload} compact />
          ) : limitations.data ? (
            <>
              <div className="flex items-start gap-3 rounded-xl border border-warn-600/20 bg-warn-50 p-4 text-[13px] leading-relaxed text-ink-700">
                <Info className="mt-0.5 size-4 shrink-0 text-warn-700" aria-hidden="true" />
                <p className="font-medium">{limitations.data.notice}</p>
              </div>
              <dl className="grid gap-3 sm:grid-cols-2">
                {limitations.data.items.map((item) => (
                  <div key={item.id} className="rounded-xl border border-line bg-surface/60 p-4">
                    <dt className="text-sm font-semibold text-ink-900">{item.title}</dt>
                    <dd className="mt-1 text-[13px] leading-relaxed text-ink-600">{item.detail}</dd>
                  </div>
                ))}
              </dl>
              <p className="text-xs text-ink-500">
                Capability: {limitations.data.capability.historical_distribution} historical distribution ·
                {' '}{limitations.data.capability.booking_window_analysis} booking windows ·
                {' '}{limitations.data.capability.true_time_series_forecasting.toLowerCase()} time-series forecasting.
              </p>
            </>
          ) : null}
        </CardBody>
      </Card>
    </div>
  )
}
