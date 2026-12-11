import { AlertTriangle, FlaskConical, ShieldCheck, Telescope } from 'lucide-react'
import { useState } from 'react'

import { Badge } from '../components/ui/Badge'
import { Card, CardBody, CardHeader, StatCard } from '../components/ui/Card'
import { EmptyState, ErrorState, Skeleton } from '../components/ui/Feedback'
import { PageHeader } from '../components/ui/PageHeader'
import { useAsync } from '../hooks/useAsync'
import { api } from '../lib/api/endpoints'
import type {
  ResearchComparisonRow,
  ResearchLibraryStatus,
  ResearchMetrics,
  ResearchSnapshot,
} from '../lib/api/types'
import { formatINR, formatNumber, formatPercent, formatSignedINR } from '../lib/format'

const DIMENSIONS = [
  { key: 'route', label: 'Route' },
  { key: 'airline', label: 'Airline' },
  { key: 'cabin', label: 'Cabin' },
  { key: 'source', label: 'Origin' },
  { key: 'destination', label: 'Destination' },
  { key: 'days_left_group', label: 'Booking window' },
  { key: 'duration_group', label: 'Duration' },
  { key: 'price_band', label: 'Price band' },
] as const

type DimensionKey = (typeof DIMENSIONS)[number]['key']

function num(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null
}

function metric(block: ResearchMetrics | undefined, key: string): number | null {
  return num(block?.[key])
}

function libraryEntries(
  libraries: Record<string, ResearchLibraryStatus> | undefined,
): [string, ResearchLibraryStatus][] {
  return Object.entries(libraries ?? {})
}

function SnapshotTable({
  baseline,
  frozen,
}: {
  baseline: ResearchSnapshot
  frozen: ResearchSnapshot
}) {
  const rows: { key: string; label: string; digits?: number; percent?: boolean }[] = [
    { key: 'mae', label: 'MAE' },
    { key: 'rmse', label: 'RMSE' },
    { key: 'r2', label: 'R²', digits: 6 },
    { key: 'mape_pct', label: 'MAPE', percent: true },
    { key: 'mdape_pct', label: 'MdAPE', percent: true },
    { key: 'p90_abs_error', label: 'P90 absolute error' },
    { key: 'bias_mean_error', label: 'Mean bias' },
  ]
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[520px] text-sm">
        <caption className="sr-only">
          Frozen research candidate compared with the Phase 3 baseline re-fit
        </caption>
        <thead>
          <tr className="border-b border-line text-left text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
            <th scope="col" className="py-2 pr-3">Metric</th>
            <th scope="col" className="py-2 pr-3">Baseline (validation)</th>
            <th scope="col" className="py-2 pr-3">Candidate (validation)</th>
            <th scope="col" className="py-2 pr-3">Baseline (test)</th>
            <th scope="col" className="py-2">Candidate (test)</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const cells = [
              metric(baseline.validation, row.key),
              metric(frozen.validation, row.key),
              metric(baseline.test, row.key),
              metric(frozen.test, row.key),
            ]
            return (
              <tr key={row.key} className="border-b border-line/60 last:border-0">
                <th scope="row" className="py-2 pr-3 text-left font-medium text-ink-700">
                  {row.label}
                </th>
                {cells.map((value, index) => (
                  <td key={index} className="tnum py-2 pr-3 text-ink-700">
                    {row.percent
                      ? formatPercent(value)
                      : row.digits === 6
                        ? value === null
                          ? '—'
                          : value.toFixed(6)
                        : formatINR(value)}
                  </td>
                ))}
              </tr>
            )
          })}
        </tbody>
      </table>
      <p className="mt-3 text-xs leading-relaxed text-ink-500">
        R² describes variance explained on a fixed holdout; it is not an accuracy percentage. MAPE is a
        percentage error and is reported next to the more robust MdAPE.
      </p>
    </div>
  )
}

function ComparisonTable({ rows }: { rows: ResearchComparisonRow[] }) {
  return (
    <div className="max-h-[520px] overflow-auto">
      <table className="w-full min-w-[720px] text-sm">
        <caption className="sr-only">Phase 24 experiment comparison</caption>
        <thead className="sticky top-0 bg-surface">
          <tr className="border-b border-line text-left text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
            <th scope="col" className="py-2 pr-3">Model</th>
            <th scope="col" className="py-2 pr-3">Stage</th>
            <th scope="col" className="py-2 pr-3">Val MAE</th>
            <th scope="col" className="py-2 pr-3">Val MAPE</th>
            <th scope="col" className="py-2 pr-3">Test MAE</th>
            <th scope="col" className="py-2 pr-3">Fit (s)</th>
            <th scope="col" className="py-2">Status</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.experiment_id} className="border-b border-line/60 last:border-0">
              <td className="py-2 pr-3 text-ink-700">{row.model_label}</td>
              <td className="py-2 pr-3 text-ink-500">{row.stage}</td>
              <td className="tnum py-2 pr-3 text-ink-700">{formatINR(num(row.val_mae))}</td>
              <td className="tnum py-2 pr-3 text-ink-500">{formatPercent(num(row.val_mape_pct))}</td>
              <td className="tnum py-2 pr-3 text-ink-700">
                {row.test_mae === null ? 'not evaluated' : formatINR(num(row.test_mae))}
              </td>
              <td className="tnum py-2 pr-3 text-ink-500">
                {num(row.fit_seconds) === null ? '—' : num(row.fit_seconds)?.toFixed(1)}
              </td>
              <td className="py-2">
                {row.status === 'completed' ? (
                  <Badge tone="neutral">recorded</Badge>
                ) : (
                  <Badge tone="danger">{row.status}</Badge>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-3 text-xs leading-relaxed text-ink-500">
        A test value exists only for the frozen candidate (and the baseline reproduction audit): the test
        split was read once, after selection was frozen on validation.
      </p>
    </div>
  )
}

export default function ModelResearchPage() {
  const [dimension, setDimension] = useState<DimensionKey>('route')
  const overview = useAsync((signal) => api.modelResearchOverview({ signal }), [])
  const comparison = useAsync((signal) => api.modelResearchComparison({}, { signal }), [])
  const board = useAsync((signal) => api.modelResearchLeaderboard({ signal }), [])
  const segments = useAsync(
    (signal) => api.modelResearchSegments({ dimension, limit: 25, offset: 0 }, { signal }),
    [dimension],
  )

  if (overview.loading) {
    return (
      <div className="space-y-5">
        <Skeleton className="h-9 w-64" />
        <Skeleton className="h-28 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    )
  }
  if (overview.error) {
    return <ErrorState error={overview.error} onRetry={overview.reload} />
  }

  const data = overview.data!
  const improvement = data.improvement
  const hzr = data.hzr_business as {
    phase3_reference?: { mae?: number; bias?: number; n?: number }
    frozen_test?: { mae?: number; bias?: number; bias_mean_error?: number; n?: number } | null
    business_only?: { frozen_test?: { mae?: number; bias_mean_error?: number; n?: number } | null }
  }
  const frozenHzr = hzr.frozen_test ?? null
  const frozenBusiness = hzr.business_only?.frozen_test ?? null
  const rows = comparison.data?.rows ?? []
  const finalists = rows.filter((row) => row.stage === 'final')
  const frozenRow = rows.find((row) => row.stage === 'frozen') ?? null
  const movement = board.data?.rank_movement ?? []

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Phase 24 · Research"
        title="Model research"
        description="Bounded hyperparameter screening across four tree families, per-family finalists, validation-only ensembles and one post-freeze test evaluation. Research evidence only — the active model is unchanged."
      />

      <div className="flex flex-wrap items-start gap-3 rounded-xl border border-amber-300/60 bg-amber-50 px-4 py-3 text-sm">
        <FlaskConical className="mt-0.5 size-4 shrink-0 text-amber-700" aria-hidden="true" />
        <div className="min-w-0">
          <p className="font-semibold text-amber-900">
            Experimental · {data.status_active_model.replace(/_/g, ' ')}
          </p>
          <p className="mt-1 leading-relaxed text-amber-900/80">{data.note}</p>
          <p className="mt-1 text-xs text-amber-900/70">
            Active artifact sha256 {String(data.active_model_unchanged.sha256 ?? '').slice(0, 16)}… ·{' '}
            {formatNumber(data.active_model_unchanged.bytes ?? null)} bytes
          </p>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Frozen candidate"
          value={data.frozen.model_label ?? '—'}
          hint={`Validation MAE ${formatINR(metric(data.frozen.validation, 'mae'))}`}
          tone="brand"
        />
        <StatCard
          label="Test MAE"
          value={formatINR(metric(data.frozen.test, 'mae'))}
          hint={`RMSE ${formatINR(metric(data.frozen.test, 'rmse'))} · R² ${metric(data.frozen.test, 'r2')?.toFixed(6) ?? '—'}`}
        />
        <StatCard
          label="Test MAE vs baseline"
          value={improvement.test_mae_pct === null ? '—' : formatPercent(improvement.test_mae_pct, 2)}
          hint={`${formatSignedINR(improvement.test_mae_delta_inr ?? 0)} INR · negative delta = better`}
        />
        <StatCard
          label="Experiments recorded"
          value={formatNumber(data.experiments_completed)}
          hint={`${formatNumber(data.experiments_failed)} failed · promotion: none`}
        />
      </div>

      <Card>
        <CardHeader
          title="Frozen candidate vs Phase 3 baseline re-fit"
          description="Selection used validation only; the test column is the single post-freeze evaluation."
          icon={<ShieldCheck className="size-4" aria-hidden="true" />}
        />
        <CardBody>
          {/* break-all: the experiment id has no separators and would otherwise force a 500 px min width */}
          <p className="mb-3 break-all text-xs text-ink-500">
            Experiment: <code>{data.frozen.experiment_id ?? '—'}</code>
          </p>
          <SnapshotTable baseline={data.baseline} frozen={data.frozen} />
        </CardBody>
      </Card>

      <Card>
        <CardHeader
          title="Experiment comparison"
          description={`${comparison.data?.count ?? 0} recorded rows. ${comparison.data?.ranking_rule ?? ''}`}
          icon={<Telescope className="size-4" aria-hidden="true" />}
        />
        <CardBody>
          {comparison.error ? (
            <ErrorState error={comparison.error} onRetry={comparison.reload} compact />
          ) : comparison.loading ? (
            <Skeleton className="h-48 w-full" />
          ) : rows.length === 0 ? (
            <EmptyState title="No comparison rows" description="Run the Phase 24 study to record experiments." />
          ) : (
            <ComparisonTable rows={[...finalists, ...(frozenRow ? [frozenRow] : []), ...rows.filter((row) => row.stage !== 'final' && row.stage !== 'frozen')]} />
          )}
        </CardBody>
      </Card>

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_340px] lg:items-start [&>*]:min-w-0">
        <Card>
          <CardHeader
            title="Test-split segments of the frozen candidate"
            description={segments.data?.note ?? 'Segments below the minimum sample are flagged, not hidden.'}
            actions={
              <label className="flex items-center gap-2 text-xs text-ink-500">
                <span>Dimension</span>
                <select
                  className="input py-1.5 text-xs"
                  value={dimension}
                  onChange={(event) => setDimension(event.target.value as DimensionKey)}
                  aria-label="Segment dimension"
                >
                  {DIMENSIONS.map((item) => (
                    <option key={item.key} value={item.key}>
                      {item.label}
                    </option>
                  ))}
                </select>
              </label>
            }
          />
          <CardBody>
            {segments.error ? (
              <ErrorState error={segments.error} onRetry={segments.reload} compact />
            ) : segments.loading ? (
              <Skeleton className="h-48 w-full" />
            ) : (segments.data?.items ?? []).length === 0 ? (
              <EmptyState title="No segment rows" description="This dimension has no recorded segments." />
            ) : (
              <div className="max-h-[420px] overflow-auto">
                <table className="w-full min-w-[540px] text-sm">
                  <caption className="sr-only">Segment metrics of the frozen candidate on the test split</caption>
                  <thead className="sticky top-0 bg-surface">
                    <tr className="border-b border-line text-left text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
                      <th scope="col" className="py-2 pr-3">Segment</th>
                      <th scope="col" className="py-2 pr-3">n</th>
                      <th scope="col" className="py-2 pr-3">MAE</th>
                      <th scope="col" className="py-2 pr-3">Bias</th>
                      <th scope="col" className="py-2">Sample</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(segments.data?.items ?? []).map((row) => (
                      <tr key={row.group} className="border-b border-line/60 last:border-0">
                        <td className="py-2 pr-3 text-ink-700">{row.group}</td>
                        <td className="tnum py-2 pr-3 text-ink-500">{formatNumber(row.n)}</td>
                        <td className="tnum py-2 pr-3 text-ink-700">{formatINR(row.mae)}</td>
                        <td className="tnum py-2 pr-3 text-ink-500">{formatSignedINR(row.bias ?? 0)}</td>
                        <td className="py-2 text-xs text-ink-500">
                          {row.sufficient_sample === false ? (
                            <Badge tone="warn">small sample</Badge>
                          ) : (
                            'sufficient'
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardBody>
        </Card>

        <div className="space-y-5">
          <Card>
            <CardHeader
              title="Hyderabad–Bangalore (all cabins)"
              description="The documented Phase 3 weak segment on the test split; the Business-only slice of the same route is a separate population."
            />
            <CardBody className="space-y-2 text-sm text-ink-700">
              <p>
                <span className="font-medium">Phase 3 reference:</span>{' '}
                {formatINR(hzr.phase3_reference?.mae ?? null)} MAE, bias{' '}
                {formatSignedINR(hzr.phase3_reference?.bias ?? 0)}, n{' '}
                {formatNumber(hzr.phase3_reference?.n ?? null)}
              </p>
              {frozenHzr ? (
                <p>
                  <span className="font-medium">Frozen candidate:</span>{' '}
                  {formatINR(frozenHzr.mae ?? null)} MAE, bias{' '}
                  {formatSignedINR(frozenHzr.bias ?? frozenHzr.bias_mean_error ?? 0)}, n{' '}
                  {formatNumber(frozenHzr.n ?? null)}
                </p>
              ) : (
                <p className="text-ink-500">The frozen candidate has no recorded segment for this slice.</p>
              )}
              {frozenBusiness ? (
                <p className="text-xs text-ink-500">
                  Business-only slice: {formatINR(frozenBusiness.mae ?? null)} MAE, bias{' '}
                  {formatSignedINR(frozenBusiness.bias_mean_error ?? 0)}, n{' '}
                  {formatNumber(frozenBusiness.n ?? null)} — no published Phase 3 figure exists for this
                  exact slice.
                </p>
              ) : null}
              <p className="flex items-start gap-2 text-xs leading-relaxed text-ink-500">
                <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
                Persistent positive bias means this segment is systematically over-predicted; the research
                candidate does not remove it.
              </p>
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Search protocol" description="Bounded by construction; no unbounded search exists." />
            <CardBody className="space-y-3 text-sm text-ink-700">
              <p>{data.optimization.method}</p>
              <ul className="space-y-1 text-xs text-ink-500">
                <li>
                  Grid: {Object.entries(data.optimization.grid_per_family ?? {}).map(([family, count]) => `${family} ${count}`).join(' · ')}
                </li>
                <li>
                  Screening: {formatNumber(data.optimization.screen_rows?.train ?? null)} train /{' '}
                  {formatNumber(data.optimization.screen_rows?.validation ?? null)} validation rows
                </li>
                <li>Finalists per family refit on the full training partition: {data.optimization.finalists_per_family}</li>
                <li>Ensemble weight step: {data.optimization.ensemble_weight_step} (validation only)</li>
              </ul>
              <div>
                <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
                  Optional libraries
                </p>
                <ul className="mt-1 space-y-1 text-xs">
                  {libraryEntries(data.optional_libraries).map(([name, status]) => (
                    <li key={name} className="flex items-center justify-between gap-2">
                      <span className="text-ink-700">{name}</span>
                      <Badge tone={status.available ? 'success' : 'neutral'}>{status.status}</Badge>
                    </li>
                  ))}
                </ul>
                <p className="mt-2 text-xs leading-relaxed text-ink-500">
                  A missing library is reported as NOT AVAILABLE; nothing was installed and no placeholder
                  metrics were produced for it.
                </p>
              </div>
            </CardBody>
          </Card>
        </div>
      </div>

      <Card>
        <CardHeader
          title="Screening → finalist stability"
          description="Where a candidate ranked on the screening subsample and how it scored after the full-training refit. Movement is a stability signal, not a failure."
        />
        <CardBody>
          {movement.length === 0 ? (
            <EmptyState title="No rank movement recorded" description="Run the screening and finalist stages." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[560px] text-sm">
                <caption className="sr-only">Screening rank and finalist validation MAE</caption>
                <thead>
                  <tr className="border-b border-line text-left text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
                    <th scope="col" className="py-2 pr-3">Rank</th>
                    <th scope="col" className="py-2 pr-3">Candidate</th>
                    <th scope="col" className="py-2 pr-3">Family</th>
                    <th scope="col" className="py-2 pr-3">Screen val MAE</th>
                    <th scope="col" className="py-2 pr-3">Final val MAE</th>
                    <th scope="col" className="py-2">Finalist</th>
                  </tr>
                </thead>
                <tbody>
                  {movement.map((row) => (
                    <tr key={row.candidate_id ?? `${row.model_family}-${row.screen_rank}`} className="border-b border-line/60 last:border-0">
                      <td className="tnum py-2 pr-3 text-ink-500">{row.screen_rank}</td>
                      <td className="py-2 pr-3 text-ink-700">{row.candidate_id}</td>
                      <td className="py-2 pr-3 text-ink-500">{row.model_family}</td>
                      <td className="tnum py-2 pr-3 text-ink-700">{formatINR(row.screen_val_mae)}</td>
                      <td className="tnum py-2 pr-3 text-ink-700">
                        {row.final_val_mae === null ? '—' : formatINR(row.final_val_mae)}
                      </td>
                      <td className="py-2 text-xs text-ink-500">{row.finalist ? 'yes' : 'no'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardBody>
      </Card>
    </div>
  )
}
