import { BookOpen, Cpu, Database, Gauge, Layers, Target, TriangleAlert } from 'lucide-react'

import { Alert } from '../components/ui/Alert'
import { Badge } from '../components/ui/Badge'
import { Card, CardHeader } from '../components/ui/Card'
import { ErrorState, Skeleton } from '../components/ui/Feedback'
import { PageHeader } from '../components/ui/PageHeader'
import { useAsync } from '../hooks/useAsync'
import { api } from '../lib/api/endpoints'
import { formatINR, formatNumber, formatPercent } from '../lib/format'

const METRIC_ROWS = [
  { key: 'mae', label: 'MAE', format: (value: number | null) => formatINR(value) },
  { key: 'rmse', label: 'RMSE', format: (value: number | null) => formatINR(value) },
  { key: 'r2', label: 'R²', format: (value: number | null) => (value === null ? '—' : value.toFixed(4)) },
  { key: 'mdape_pct', label: 'MDAPE', format: (value: number | null) => formatPercent(value, 2) },
  { key: 'p90_abs_error', label: 'P90 abs. error', format: (value: number | null) => formatINR(value) },
  { key: 'bias_mean_error', label: 'Mean error (bias)', format: (value: number | null) => (value === null ? '—' : formatINR(value)) },
  { key: 'n', label: 'Rows', format: (value: number | null) => formatNumber(value) },
] as const

export default function ModelPage() {
  const model = useAsync((signal) => api.modelInfo({ signal }), [])

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Model card"
        title="About the model"
        description="Every value on this page is returned by /api/v1/model-info. Metrics are reported on the held-out split used in Phase 3; the test set was never used to choose the model."
      />

      {model.error ? <ErrorState error={model.error} onRetry={model.reload} /> : null}

      {model.loading ? (
        <div className="space-y-4" aria-busy="true">
          <Skeleton className="h-28" />
          <div className="grid gap-4 sm:grid-cols-2">
            <Skeleton className="h-64" />
            <Skeleton className="h-64" />
          </div>
          <Skeleton className="h-52" />
        </div>
      ) : null}

      {model.data ? (
        <>
          <Card>
            <div className="flex flex-col gap-5 p-5 sm:flex-row sm:items-center sm:justify-between sm:p-6">
              <div className="flex items-center gap-4">
                <span className="grid size-12 place-items-center rounded-2xl bg-brand-600 text-white">
                  <Cpu className="size-6" aria-hidden="true" />
                </span>
                <div>
                  <h2 className="text-xl font-semibold text-ink-900">{model.data.name}</h2>
                  <p className="mt-0.5 text-[13px] text-ink-500">
                    {model.data.version} · {model.data.family} family · target{' '}
                    <span className="font-mono text-xs">{model.data.target}</span>
                  </p>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                <Badge tone={model.data.compatible ? 'success' : 'danger'}>
                  {model.data.compatible ? 'compatible with inference contract' : 'incompatible'}
                </Badge>
                <Badge tone="brand">{model.data.dataset.features} features</Badge>
              </div>
            </div>
            <div className="border-t border-line px-5 py-4 sm:px-6">
              <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
                Selection rule
              </p>
              <p className="mt-1 text-[13px] leading-relaxed text-ink-700">{model.data.selection_rule}</p>
            </div>
          </Card>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader
                title="Held-out metrics"
                description="Validation was used for selection; the test split is reported for honesty, not tuning."
                icon={<Target className="size-4.5" aria-hidden="true" />}
              />
              <div className="mt-4 overflow-x-auto">
                <table className="w-full border-collapse text-sm">
                  <caption className="sr-only">Model metrics by split</caption>
                  <thead>
                    <tr className="border-y border-line bg-canvas/60">
                      <th scope="col" className="table-head">Metric</th>
                      <th scope="col" className="table-head text-right">Validation</th>
                      <th scope="col" className="table-head text-right">Test</th>
                    </tr>
                  </thead>
                  <tbody>
                    {METRIC_ROWS.map((row) => (
                      <tr key={row.key} className="border-b border-line/70 last:border-0">
                        <th scope="row" className="table-cell text-left font-medium text-ink-700">
                          {row.label}
                        </th>
                        <td className="table-cell tnum text-right">
                          {row.format(model.data?.metrics.validation?.[row.key] ?? null)}
                        </td>
                        <td className="table-cell tnum text-right font-semibold text-ink-900">
                          {row.format(model.data?.metrics.test?.[row.key] ?? null)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>

            <Card>
              <CardHeader
                title="Dataset"
                description={model.data.dataset.name}
                icon={<Database className="size-4.5" aria-hidden="true" />}
              />
              <div className="card-pad pt-4">
                <dl className="grid grid-cols-2 gap-4 text-sm">
                  <Fact label="Rows" value={formatNumber(model.data.dataset.rows)} />
                  <Fact label="Features" value={String(model.data.dataset.features)} />
                  <Fact label="Airlines" value={String(model.data.dataset.airlines)} />
                  <Fact label="Directional routes" value={String(model.data.dataset.routes)} />
                  <Fact label="Booking window" value={model.data.dataset.booking_window} span2 />
                  <Fact label="Cabins" value={model.data.dataset.cabins} span2 />
                </dl>
                <p className="mt-4 flex gap-2 rounded-lg bg-canvas px-3 py-2.5 text-[11px] leading-relaxed text-ink-500">
                  <BookOpen className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
                  {model.data.dataset.source_note}
                </p>
              </div>
            </Card>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader
                title="Prediction intervals"
                description={model.data.interval.method}
                icon={<Gauge className="size-4.5" aria-hidden="true" />}
              />
              <div className="card-pad pt-4">
                <div className="grid gap-3 sm:grid-cols-2">
                  {Object.entries(model.data.interval.coverage_by_cabin).map(([cabin, value]) => (
                    <div key={cabin} className="rounded-xl border border-line p-4">
                      <p className="text-sm font-semibold text-ink-900">{cabin}</p>
                      <p className="tnum mt-1 text-2xl font-semibold text-brand-700">
                        ±{formatINR(value.half_width_inr)}
                      </p>
                      <p className="mt-1 text-xs text-ink-500">
                        {formatPercent(value.coverage_pct, 2)} coverage on {formatNumber(value.n)} test rows
                      </p>
                      <p className="mt-2 text-[11px] text-ink-400">
                        Global width would cover {formatPercent(value.global_width_coverage_pct, 1)}
                      </p>
                    </div>
                  ))}
                </div>
                <p className="mt-3 text-xs leading-relaxed text-ink-500">{model.data.interval.caveat}</p>
              </div>
            </Card>

            <Card>
              <CardHeader
                title="Feature set"
                description="20 model inputs derived by the backend pipeline — the frontend never computes them."
                icon={<Layers className="size-4.5" aria-hidden="true" />}
              />
              <div className="card-pad space-y-4 pt-4">
                <div>
                  <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
                    Numeric ({model.data.numeric_features.length})
                  </p>
                  <ul className="mt-2 flex flex-wrap gap-1.5">
                    {model.data.numeric_features.map((feature) => (
                      <li
                        key={feature}
                        className="rounded-md bg-canvas px-2 py-1 font-mono text-[11px] text-ink-700 ring-1 ring-line"
                      >
                        {feature}
                      </li>
                    ))}
                  </ul>
                </div>
                <div>
                  <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
                    Categorical ({model.data.categorical_features.length})
                  </p>
                  <ul className="mt-2 flex flex-wrap gap-1.5">
                    {model.data.categorical_features.map((feature) => (
                      <li
                        key={feature}
                        className="rounded-md bg-brand-50 px-2 py-1 font-mono text-[11px] text-brand-700 ring-1 ring-brand-200"
                      >
                        {feature}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            </Card>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader
                title="Documented limitations"
                description="Carried forward from the Phase 3 model card."
                icon={<TriangleAlert className="size-4.5" aria-hidden="true" />}
              />
              <ul className="card-pad space-y-2.5 pt-4">
                {model.data.limitations.map((limitation) => (
                  <li key={limitation} className="flex gap-2.5 text-[13px] leading-relaxed text-ink-700">
                    <span className="mt-1.5 size-1.5 shrink-0 rounded-full bg-warn-600" aria-hidden="true" />
                    {limitation}
                  </li>
                ))}
              </ul>
            </Card>

            <div className="space-y-4">
              <Card className="card-pad">
                <h2 className="text-sm font-semibold text-ink-900">Known weaknesses</h2>
                <p className="mt-1 text-xs text-ink-500">
                  Segment-level diagnostics from the Phase 3 evaluation. Expect wider real errors here.
                </p>
                <ul className="mt-3 space-y-2">
                  {model.data.known_weaknesses.map((item) => (
                    <li
                      key={item}
                      className="rounded-lg border border-warn-600/20 bg-warn-50 px-3 py-2 text-[12px] leading-relaxed text-ink-700"
                    >
                      {item}
                    </li>
                  ))}
                </ul>
              </Card>

              {model.data.warnings.length > 0 ? (
                <Alert tone="info" title="Serving adjustments">
                  <ul className="list-disc space-y-1 pl-4">
                    {model.data.warnings.map((warning) => (
                      <li key={warning}>{warning}</li>
                    ))}
                  </ul>
                </Alert>
              ) : null}
            </div>
          </div>
        </>
      ) : null}
    </div>
  )
}

function Fact({ label, value, span2 = false }: { label: string; value: string; span2?: boolean }) {
  return (
    <div className={span2 ? 'col-span-2 min-w-0' : 'min-w-0'}>
      <dt className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">{label}</dt>
      <dd className="mt-0.5 text-[13px] font-medium text-ink-900">{value}</dd>
    </div>
  )
}
