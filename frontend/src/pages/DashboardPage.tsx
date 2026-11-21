import {
  Activity,
  ArrowRight,
  BrainCircuit,
  ChartColumn,
  Database,
  Gauge,
  History,
  PlaneTakeoff,
  Sparkles,
  Target,
  TriangleAlert,
} from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { Badge } from '../components/ui/Badge'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { Card, CardHeader, StatCard } from '../components/ui/Card'
import { ErrorState, Skeleton } from '../components/ui/Feedback'
import { PageGrid, PageHeader } from '../components/ui/PageHeader'
import { useAsync } from '../hooks/useAsync'
import { api } from '../lib/api/endpoints'
import {
  formatINR,
  formatNumber,
  formatPercent,
  formatRelative,
  stopLabel,
} from '../lib/format'
import { ApiError } from '../lib/api/client'

export default function DashboardPage() {
  const model = useAsync((signal) => api.modelInfo({ signal }), [])
  const health = useAsync((signal) => api.health({ signal }), [])
  const recent = useAsync((signal) => api.history({ limit: 5, offset: 0 }, { signal }), [])

  const test = model.data?.metrics.test
  const dataset = model.data?.dataset
  const interval = model.data?.interval
  // The service can be alive while the model is not loaded. Say so plainly instead of leaving four
  // empty metric tiles that look like missing data with a healthy service.
  const modelUnavailable = Boolean(health.data && !health.data.model.loaded)

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="SIH 2026 · SIH26056"
        title="Airfare estimation overview"
        description="A Random Forest trained on 300k Indian domestic fare records, served through the Phase 4 API with calibrated prediction intervals and SHAP explanations."
        actions={
          <>
            <Link to="/model" className="btn-secondary">
              Model card
            </Link>
            <Link to="/predict" className="btn-primary">
              <Sparkles className="size-4" aria-hidden="true" />
              Estimate a fare
            </Link>
          </>
        }
      />

      <section className="card overflow-hidden border-brand-200">
        <div className="grid gap-6 bg-gradient-to-br from-brand-50 via-brand-50/70 to-surface p-6 sm:p-8 lg:grid-cols-[minmax(0,1fr)_320px] lg:items-center">
          <div>
            <Badge tone="brand">
              {model.data ? `${model.data.name} · ${model.data.version}` : 'Model'}
            </Badge>
            <h2 className="mt-3 text-2xl font-semibold tracking-tight text-ink-900 sm:text-3xl">
              Estimates you can interrogate, not just read.
            </h2>
            <p className="mt-2 max-w-xl text-sm leading-relaxed text-ink-700">
              Each fare comes with a conformal prediction interval, the exact inputs the model
              received, and per-feature SHAP attributions that add up to the estimate. No live airline
              prices are shown, because none are available to this model.
            </p>
            <div className="mt-5 flex flex-wrap gap-2">
              <Link to="/predict" className="btn-primary">
                <PlaneTakeoff className="size-4" aria-hidden="true" />
                Start an estimate
              </Link>
              <Link to="/explain" className="btn-secondary">
                <BrainCircuit className="size-4" aria-hidden="true" />
                See an explanation
              </Link>
            </div>
          </div>
          <dl className="grid grid-cols-2 gap-3">
            <HeroStat label="Test MAE" value={test ? formatINR(test.mae) : '—'} />
            <HeroStat label="Test R²" value={test ? test.r2?.toFixed(3) ?? '—' : '—'} />
            <HeroStat label="Coverage" value={interval ? formatPercent(interval.empirical_coverage_pct, 2) : '—'} />
            <HeroStat label="Training rows" value={dataset ? formatNumber(dataset.rows) : '—'} />
          </dl>
        </div>
      </section>

      {modelUnavailable ? (
        <Alert tone="danger" title="Prediction model unavailable" live>
          <p>
            The API is running and reachable, but it started without the trained Phase 3 model, so
            estimates, explanations and advice cannot be produced. The history and status pages keep
            working.
          </p>
          <p className="mt-1 text-xs">
            {health.data?.model.error ?? 'The model artifact is not loaded.'} Provision{' '}
            <span className="font-mono">models/phase3/best_model.joblib</span> and restart the
            backend; retrying this page will not change anything.
          </p>
        </Alert>
      ) : model.error ? (
        <ErrorState error={model.error} onRetry={model.reload} />
      ) : null}
      {health.error ? <ErrorState error={health.error} onRetry={health.reload} compact /> : null}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {model.loading ? (
          Array.from({ length: 4 }).map((_, index) => <Skeleton key={index} className="h-[104px]" />)
        ) : (
          <>
            <StatCard
              label="Test MAE"
              value={test ? formatINR(test.mae) : '—'}
              hint={test?.n ? `n=${formatNumber(test.n)} held-out rows` : 'from /model-info'}
              icon={<Target className="size-4" />}
            />
            <StatCard
              label="Test RMSE"
              value={test ? formatINR(test.rmse) : '—'}
              hint={test ? `MDAPE ${formatPercent(test.mdape_pct, 2)}` : ''}
              icon={<Gauge className="size-4" />}
            />
            <StatCard
              label="Test R²"
              value={test?.r2 !== null && test?.r2 !== undefined ? test.r2.toFixed(3) : '—'}
              hint="Variance explained on the test split"
              icon={<ChartColumn className="size-4" />}
            />
            <StatCard
              label="Corpus"
              value={dataset ? formatNumber(dataset.rows) : '—'}
              hint={dataset ? `${dataset.airlines} airlines · ${dataset.routes} directional routes` : ''}
              icon={<Database className="size-4" />}
              tone="brand"
            />
          </>
        )}
      </div>

      <PageGrid>
        <div className="space-y-5">
          <Card>
            <CardHeader
              title="Recent estimates"
              description="The last five records returned by the history API."
              icon={<History className="size-4.5" aria-hidden="true" />}
              actions={
                <Link to="/history" className="text-xs font-semibold text-brand-700 hover:text-brand-800">
                  View all
                </Link>
              }
            />
            <div className="mt-4">
              {recent.loading && !recent.data ? (
                <div className="space-y-2 px-5 pb-5" aria-busy="true">
                  {Array.from({ length: 3 }).map((_, index) => (
                    <Skeleton key={index} className="h-11" />
                  ))}
                </div>
              ) : recent.error ? (
                <div className="px-5 pb-5">
                  <HistoryUnavailable error={recent.error} />
                </div>
              ) : recent.data && recent.data.items.length > 0 ? (
                <ul className="divide-y divide-line border-t border-line">
                  {recent.data.items.map((record) => (
                    <li key={record.id}>
                      <Link
                        to={`/history/${record.id}`}
                        className="flex items-center justify-between gap-3 px-5 py-3 transition-colors hover:bg-brand-50/50"
                      >
                        <div className="min-w-0">
                          <p className="truncate text-sm font-medium text-ink-900">
                            {record.source_city} → {record.destination_city}
                          </p>
                          <p className="mt-0.5 truncate text-[11px] text-ink-500">
                            {record.airline} · {record.cabin} · {stopLabel(record.stops)} ·{' '}
                            {formatRelative(record.created_at)}
                          </p>
                        </div>
                        <span className="tnum shrink-0 text-sm font-semibold text-ink-900">
                          {formatINR(record.predicted_fare)}
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
              ) : (
                <div className="px-5 pb-5">
                  <p className="rounded-xl border border-dashed border-line-strong px-4 py-6 text-center text-[13px] text-ink-500">
                    No stored estimates yet.{' '}
                    <Link to="/predict" className="font-semibold text-brand-700 hover:text-brand-800">
                      Generate one
                    </Link>{' '}
                    to populate the history.
                  </p>
                </div>
              )}
            </div>
          </Card>

          <Card>
            <CardHeader
              title="How an estimate is produced"
              description="Three API calls, each doing one job."
            />
            <ol className="grid gap-3 px-5 py-5 sm:grid-cols-3 sm:px-6">
              {[
                {
                  step: '1',
                  title: 'Predict',
                  body: 'Phase 3 pipeline runs the trained forest on one encoded row and adds the cabin-specific conformal width.',
                },
                {
                  step: '2',
                  title: 'Store',
                  body: 'The estimate is written to prediction history with its request id and latency.',
                },
                {
                  step: '3',
                  title: 'Explain',
                  body: 'SHAP TreeExplainer attributes the estimate to features; the values sum back to the fare.',
                },
              ].map((item) => (
                <li key={item.step} className="rounded-xl border border-line bg-canvas/60 p-4">
                  <span className="grid size-7 place-items-center rounded-lg bg-brand-600 text-xs font-semibold text-white">
                    {item.step}
                  </span>
                  <p className="mt-2 text-sm font-semibold text-ink-900">{item.title}</p>
                  <p className="mt-1 text-xs leading-relaxed text-ink-500">{item.body}</p>
                </li>
              ))}
            </ol>
          </Card>
        </div>

        <aside className="space-y-4">
          <Card className="card-pad">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-ink-900">
              <Activity className="size-4 text-brand-600" aria-hidden="true" />
              Service snapshot
            </h2>
            <dl className="mt-3 space-y-3 text-[13px]">
              <Row label="API status">
                {health.data ? (
                  <Badge tone={health.data.status === 'ok' ? 'success' : 'warn'}>
                    {health.data.status}
                  </Badge>
                ) : (
                  <span className="text-ink-500">{health.loading ? 'checking…' : 'unreachable'}</span>
                )}
              </Row>
              <Row label="Model loaded">
                {health.data ? (
                  <Badge tone={health.data.model.loaded ? 'success' : 'danger'}>
                    {health.data.model.loaded ? 'yes' : 'no'}
                  </Badge>
                ) : (
                  <span className="text-ink-500">—</span>
                )}
              </Row>
              <Row label="Load time">
                <span className="tnum text-ink-900">
                  {health.data?.model.load_seconds ? `${health.data.model.load_seconds.toFixed(2)} s` : '—'}
                </span>
              </Row>
              <Row label="Database">
                <span className="text-ink-900">
                  {health.data?.database.status ?? '—'}
                  {health.data?.database.dialect ? ` · ${health.data.database.dialect}` : ''}
                </span>
              </Row>
              <Row label="Environment">
                <span className="font-mono text-xs text-ink-700">{health.data?.environment ?? '—'}</span>
              </Row>
            </dl>
            <Link to="/status" className="btn-secondary mt-4 w-full">
              Open status page
            </Link>
          </Card>

          {interval ? (
            <Card className="card-pad">
              <h2 className="text-sm font-semibold text-ink-900">Interval calibration</h2>
              <p className="mt-1 text-xs leading-relaxed text-ink-500">
                {formatPercent(interval.nominal_coverage ? interval.nominal_coverage * 100 : null, 0)}{' '}
                nominal coverage, measured {formatPercent(interval.empirical_coverage_pct, 2)} on the test
                split.
              </p>
              <ul className="mt-3 space-y-3">
                {Object.entries(interval.coverage_by_cabin).map(([cabin, value]) => (
                  <li key={cabin}>
                    <div className="flex items-baseline justify-between gap-2 text-xs">
                      <span className="font-medium text-ink-700">
                        {cabin} <span className="text-ink-400">±{formatINR(value.half_width_inr)}</span>
                      </span>
                      <span className="tnum text-ink-900">{formatPercent(value.coverage_pct, 2)}</span>
                    </div>
                    <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-brand-50">
                      <div
                        className="h-full rounded-full bg-brand-600"
                        style={{ width: `${Math.min(100, value.coverage_pct)}%` }}
                      />
                    </div>
                    <p className="mt-1 text-[10px] text-ink-400">
                      {formatNumber(value.n)} test rows · a single global width would have covered{' '}
                      {formatPercent(value.global_width_coverage_pct, 1)}
                    </p>
                  </li>
                ))}
              </ul>
            </Card>
          ) : null}

          {model.data && model.data.known_weaknesses.length > 0 ? (
            <Card className="card-pad">
              <h2 className="flex items-center gap-2 text-sm font-semibold text-ink-900">
                <TriangleAlert className="size-4 text-warn-600" aria-hidden="true" />
                Known weaknesses
              </h2>
              <ul className="mt-2 space-y-1.5 text-[12px] leading-relaxed text-ink-500">
                {model.data.known_weaknesses.slice(0, 3).map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
              <Link
                to="/model"
                className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-brand-700 hover:text-brand-800"
              >
                Full model card <ArrowRight className="size-3" aria-hidden="true" />
              </Link>
            </Card>
          ) : null}

          <Button
            variant="secondary"
            onClick={() => {
              model.reload()
              health.reload()
              recent.reload()
            }}
            className="w-full"
          >
            Refresh data
          </Button>
        </aside>
      </PageGrid>
    </div>
  )
}

function HeroStat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-white/70 bg-white/80 px-3.5 py-3 backdrop-blur">
      <dt className="text-[10px] font-semibold tracking-wider text-ink-500 uppercase">{label}</dt>
      <dd className="tnum mt-0.5 text-lg font-semibold text-ink-900">{value}</dd>
    </div>
  )
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <dt className="text-ink-500">{label}</dt>
      <dd className="text-right">{children}</dd>
    </div>
  )
}

function HistoryUnavailable({ error }: { error: ApiError }) {
  return (
    <div className="rounded-xl border border-warn-600/20 bg-warn-50 px-4 py-3 text-[13px] leading-relaxed text-ink-700">
      {error.status === 401
        ? 'Prediction history requires an API key. Add it under History → Access.'
        : error.status === 503
          ? 'Prediction history is disabled or its database is unreachable on this deployment.'
          : error.message}
    </div>
  )
}
