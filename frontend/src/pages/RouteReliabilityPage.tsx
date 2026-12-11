import { AlertTriangle, FlaskConical, Gauge, Route as RouteIcon, ShieldAlert, Target } from 'lucide-react'
import { useState } from 'react'

import { ReliabilityCategoryBadge } from '../components/results/ReliabilityPanel'
import { Badge } from '../components/ui/Badge'
import { Card, CardBody, CardHeader, StatCard } from '../components/ui/Card'
import { EmptyState, ErrorState, Skeleton } from '../components/ui/Feedback'
import { PageHeader } from '../components/ui/PageHeader'
import { useAsync } from '../hooks/useAsync'
import { api } from '../lib/api/endpoints'
import type { ReliabilityRouteRow, ReliabilitySegment } from '../lib/api/types'
import { formatINR, formatNumber, formatPercent, formatSignedINR } from '../lib/format'

const SORTS = [
  { key: 'mae', label: 'Highest MAE' },
  { key: 'n', label: 'Most observations' },
  { key: 'coverage_pct', label: 'Interval coverage' },
] as const

const CATEGORY_RULES = [
  {
    category: 'HIGH',
    rule: 'At least 30 observations for the most specific segment, segment MAE within 1.5× the global MAE, no material bias, a validated calibration and no out-of-distribution flag.',
  },
  {
    category: 'MODERATE',
    rule: 'Evidence exists but is limited (30–99 observations), or bias is material, or calibration is unavailable, or an input is unusual for the corpus.',
  },
  {
    category: 'LOW',
    rule: 'The segment MAE is more than 1.5× the global MAE, or the input carries a high-severity out-of-distribution flag.',
  },
  {
    category: 'INSUFFICIENT_EVIDENCE',
    rule: 'Fewer than 30 observations for every matching segment, so no defensible assessment exists. The global estimate is still served with that limitation.',
  },
]

function metric(value: number | null | undefined): string {
  return value === null || value === undefined ? '—' : formatINR(value)
}

function SegmentTable({
  rows,
  label,
  onSelect,
  selected,
}: {
  rows: ReliabilityRouteRow[]
  label: string
  onSelect?: (row: ReliabilityRouteRow) => void
  selected?: string | null
}) {
  return (
    <div className="max-h-[420px] overflow-auto">
      <table className="w-full min-w-[720px] text-sm">
        <caption className="sr-only">{label}</caption>
        <thead className="sticky top-0 bg-surface">
          <tr className="border-b border-line text-left text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
            <th scope="col" className="py-2 pr-3">Route</th>
            <th scope="col" className="py-2 pr-3">n</th>
            <th scope="col" className="py-2 pr-3">MAE</th>
            <th scope="col" className="py-2 pr-3">RMSE</th>
            <th scope="col" className="py-2 pr-3">Bias</th>
            <th scope="col" className="py-2 pr-3">Coverage</th>
            <th scope="col" className="py-2">Reliability</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={row.route_id}
              className={`border-b border-line/60 last:border-0 ${
                selected === row.route_id ? 'bg-brand-50/60' : ''
              }`}
            >
              <th scope="row" className="py-2 pr-3 text-left font-medium text-ink-800">
                {onSelect ? (
                  <button
                    type="button"
                    className="text-left underline-offset-2 hover:underline"
                    onClick={() => onSelect(row)}
                    aria-label={`Show details for ${row.route_id}`}
                  >
                    {row.route_id}
                  </button>
                ) : (
                  row.route_id
                )}
                <span className="ml-2 text-[11px] font-normal text-ink-400">{row.n} rows</span>
              </th>
              <td className="tnum py-2 pr-3 text-ink-500">{formatNumber(row.n)}</td>
              <td className="tnum py-2 pr-3 text-ink-700">{metric(row.mae)}</td>
              <td className="tnum py-2 pr-3 text-ink-500">{metric(row.rmse)}</td>
              <td className="tnum py-2 pr-3 text-ink-500">
                {row.mean_residual === null ? '—' : formatSignedINR(row.mean_residual)}
              </td>
              <td className="tnum py-2 pr-3 text-ink-500">{formatPercent(row.coverage_pct, 2)}</td>
              <td className="py-2">
                <ReliabilityCategoryBadge category={row.reliability_category} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function CabinTable({ rows }: { rows: (ReliabilitySegment & { half_width_inr?: number | null })[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[460px] text-sm">
        <caption className="sr-only">Cabin reliability for this route</caption>
        <thead>
          <tr className="border-b border-line text-left text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
            <th scope="col" className="py-2 pr-3">Cabin</th>
            <th scope="col" className="py-2 pr-3">n</th>
            <th scope="col" className="py-2 pr-3">MAE</th>
            <th scope="col" className="py-2 pr-3">Bias</th>
            <th scope="col" className="py-2 pr-3">Coverage</th>
            <th scope="col" className="py-2">½ width</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.group} className="border-b border-line/60 last:border-0">
              <td className="py-2 pr-3 text-ink-700">{row.group.split('|').slice(-1)[0]}</td>
              <td className="tnum py-2 pr-3 text-ink-500">{formatNumber(row.n)}</td>
              <td className="tnum py-2 pr-3 text-ink-700">{metric(row.mae)}</td>
              <td className="tnum py-2 pr-3 text-ink-500">
                {row.mean_residual === null ? '—' : formatSignedINR(row.mean_residual)}
              </td>
              <td className="tnum py-2 pr-3 text-ink-500">{formatPercent(row.coverage_pct, 2)}</td>
              <td className="tnum py-2 text-ink-500">
                {row.half_width_inr === undefined || row.half_width_inr === null
                  ? '—'
                  : formatINR(row.half_width_inr)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function RouteReliabilityPage() {
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState<(typeof SORTS)[number]['key']>('mae')
  const [selected, setSelected] = useState<ReliabilityRouteRow | null>(null)

  const overview = useAsync((signal) => api.reliabilityOverview({ signal }), [])
  const routes = useAsync(
    (signal) =>
      api.reliabilityRoutes(
        { search: search.trim() || undefined, sort, order: 'desc', limit: 50, offset: 0 },
        { signal },
      ),
    [search, sort],
  )
  const calibration = useAsync((signal) => api.reliabilityCalibration({ signal }), [])
  const ood = useAsync((signal) => api.reliabilityOodStatus({ signal }), [])
  const detail = useAsync(
    (signal) =>
      selected
        ? api.reliabilityRouteDetail(selected.source_city, selected.destination_city, { signal })
        : Promise.resolve(null),
    [selected?.route_id],
  )

  if (overview.loading) {
    return (
      <div className="space-y-5">
        <Skeleton className="h-9 w-72" />
        <Skeleton className="h-28 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    )
  }
  if (overview.error) {
    return <ErrorState error={overview.error} onRetry={overview.reload} />
  }

  const data = overview.data!
  const hb = data.hyderabad_bangalore ?? {}
  const rows = routes.data?.items ?? []
  const calibrationData = calibration.data
  const oodData = ood.data

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Phase 25 · Reliability"
        title="Route reliability"
        description="Measured error, evidence sufficiency, conformal calibration and input out-of-distribution checks for the served model — reported per route, airline and cabin. Categories describe historical evidence; they are not probabilities."
      />

      <div className="flex flex-wrap items-start gap-3 rounded-xl border border-brand-200 bg-brand-50 px-4 py-3 text-sm">
        <Gauge className="mt-0.5 size-4 shrink-0 text-brand-700" aria-hidden="true" />
        <div className="min-w-0">
          <p className="font-semibold text-brand-900">
            Active model unchanged · {data.active_model.display_name ?? 'Random Forest'}{' '}
            {data.active_model.version ?? ''}
          </p>
          <p className="mt-1 leading-relaxed text-brand-900/80">{data.note}</p>
          <p className="mt-1 font-mono text-xs break-all text-brand-900/70">
            sha256 {String(data.active_model.sha256 ?? '').slice(0, 16)}… · evidence{' '}
            {data.evidence_version}
          </p>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Routes evaluated"
          value={formatNumber(data.routes.total)}
          hint={`${data.routes.supported} supported · ${data.routes.insufficient} insufficient`}
          tone="brand"
        />
        <StatCard
          label="Limited evidence"
          value={formatNumber(data.routes.limited)}
          hint={`${data.segments.min_observations}–99 observations`}
        />
        <StatCard
          label="Weak routes"
          value={formatNumber(data.routes.weak)}
          hint="MAE above 1.5× the global MAE"
        />
        <StatCard
          label="Calibration"
          value={data.calibration.available ? 'validated' : 'unavailable'}
          hint={
            data.calibration.available
              ? `80% widths · measured coverage on the test split`
              : 'no Phase 25 calibration artifact'
          }
        />
      </div>

      <Card>
        <CardHeader
          title="Global evaluation and calibration"
          description="Test-split error of the served model and the Phase 25 conformal study (widths calibrated on validation only)."
          icon={<Target className="size-4" aria-hidden="true" />}
        />
        <CardBody className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-4">
            <div>
              <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">MAE</p>
              <p className="tnum mt-1 text-lg font-semibold text-ink-900">
                {metric(data.evaluation.mae)}
              </p>
            </div>
            <div>
              <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">RMSE</p>
              <p className="tnum mt-1 text-lg font-semibold text-ink-900">
                {metric(data.evaluation.rmse)}
              </p>
            </div>
            <div>
              <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
                Rows evaluated
              </p>
              <p className="tnum mt-1 text-lg font-semibold text-ink-900">
                {formatNumber(data.evaluation.n)}
              </p>
            </div>
            <div>
              <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
                Interval coverage
              </p>
              <p className="tnum mt-1 text-lg font-semibold text-ink-900">
                {formatPercent(data.evaluation.coverage_pct, 2)}
              </p>
            </div>
          </div>

          {calibrationData?.available ? (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[520px] text-sm">
                <caption className="sr-only">
                  Conformal half-widths and measured coverage by cabin and nominal level
                </caption>
                <thead>
                  <tr className="border-b border-line text-left text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
                    <th scope="col" className="py-2 pr-3">Cabin</th>
                    <th scope="col" className="py-2 pr-3">Nominal</th>
                    <th scope="col" className="py-2 pr-3">½ width</th>
                    <th scope="col" className="py-2 pr-3">Measured coverage</th>
                    <th scope="col" className="py-2">Coverage n</th>
                  </tr>
                </thead>
                <tbody>
                  {calibrationData.by_cabin.flatMap((cabin) =>
                    cabin.levels.map((level) => (
                      <tr key={`${cabin.cabin}-${level.nominal}`} className="border-b border-line/60 last:border-0">
                        <td className="py-2 pr-3 text-ink-700">{cabin.cabin}</td>
                        <td className="tnum py-2 pr-3 text-ink-500">
                          {formatPercent(level.nominal * 100, 0)}
                        </td>
                        <td className="tnum py-2 pr-3 text-ink-700">{metric(level.half_width_inr)}</td>
                        <td className="tnum py-2 pr-3 text-ink-700">
                          {formatPercent(level.coverage_pct, 2)}
                        </td>
                        <td className="tnum py-2 text-ink-500">{formatNumber(level.coverage_n)}</td>
                      </tr>
                    )),
                  )}
                </tbody>
              </table>
              <p className="mt-3 text-xs leading-relaxed text-ink-500">
                {calibrationData.caveat}
              </p>
            </div>
          ) : (
            <p className="flex items-start gap-2 rounded-lg border border-line bg-canvas px-3 py-2 text-xs text-ink-600">
              <FlaskConical className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
              Calibration is unavailable: no Phase 25 artifact was found, so no width is reported.
            </p>
          )}
        </CardBody>
      </Card>

      <Card>
        <CardHeader
          title="Route comparison"
          description={`${routes.data?.total ?? 0} directional routes with recorded test evaluation. Segments below ${data.segments.min_observations} observations are flagged, never dropped.`}
          icon={<RouteIcon className="size-4" aria-hidden="true" />}
          actions={
            <div className="flex w-full max-w-full flex-col gap-2 sm:w-auto sm:flex-row sm:flex-wrap sm:items-center">
              <label className="flex items-center gap-2 text-xs text-ink-500">
                <span>Search</span>
                <input
                  className="input w-full min-w-0 py-1.5 text-xs sm:w-40"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Delhi-Bangalore"
                  aria-label="Search routes"
                />
              </label>
              <label className="flex items-center gap-2 text-xs text-ink-500">
                <span className="shrink-0">Sort</span>
                <select
                  className="input py-1.5 text-xs"
                  value={sort}
                  onChange={(event) => setSort(event.target.value as typeof sort)}
                  aria-label="Sort routes"
                >
                  {SORTS.map((item) => (
                    <option key={item.key} value={item.key}>
                      {item.label}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          }
        />
        <CardBody>
          {routes.error ? (
            <ErrorState error={routes.error} onRetry={routes.reload} compact />
          ) : routes.loading ? (
            <Skeleton className="h-48 w-full" />
          ) : rows.length === 0 ? (
            <EmptyState
              title="No matching routes"
              description="No recorded route matches this search. Clear the search to see every evaluated route."
            />
          ) : (
            <>
              <SegmentTable
                rows={rows}
                label="Directional route reliability"
                onSelect={setSelected}
                selected={selected?.route_id ?? null}
              />
              <p className="mt-3 text-xs leading-relaxed text-ink-500">
                Select a route for its cabin and airline breakdown. Coverage is measured on the test
                split at the cabin's 80% nominal width.
              </p>
            </>
          )}
        </CardBody>
      </Card>

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_360px] lg:items-start [&>*]:min-w-0">
        <Card>
          <CardHeader
            title="Route details"
            description={
              selected
                ? `${selected.route_id} — historical error profile, evidence and calibration status.`
                : 'Select a route in the comparison table to inspect its evidence.'
            }
          />
          <CardBody>
            {!selected ? (
              <EmptyState
                title="No route selected"
                description="Pick a route from the comparison table above."
              />
            ) : detail.loading ? (
              <Skeleton className="h-40 w-full" />
            ) : detail.error ? (
              <ErrorState error={detail.error} onRetry={detail.reload} compact />
            ) : detail.data ? (
              <div className="space-y-4">
                {detail.data.warnings.length > 0 ? (
                  <ul className="space-y-1 rounded-lg border border-amber-300/60 bg-amber-50 px-3 py-2 text-xs leading-relaxed text-amber-900">
                    {detail.data.warnings.map((warning) => (
                      <li key={warning} className="flex items-start gap-2">
                        <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
                        <span>{warning}</span>
                      </li>
                    ))}
                  </ul>
                ) : null}
                <CabinTable rows={detail.data.by_cabin} />
                <div>
                  <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
                    By airline
                  </p>
                  <div className="mt-2 overflow-x-auto">
                    <table className="w-full min-w-[420px] text-sm">
                      <caption className="sr-only">Airline reliability on this route</caption>
                      <tbody>
                        {detail.data.by_airline.map((row) => (
                          <tr key={row.group} className="border-b border-line/60 last:border-0">
                            <td className="py-2 pr-3 text-ink-700">{row.group.split('|')[1]}</td>
                            <td className="tnum py-2 pr-3 text-ink-500">
                              n {formatNumber(row.n)}
                            </td>
                            <td className="tnum py-2 pr-3 text-ink-700">{metric(row.mae)}</td>
                            <td className="py-2">
                              <ReliabilityCategoryBadge category={row.reliability_category} />
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
                <p className="text-xs leading-relaxed text-ink-500">
                  {detail.data.calibration.note}
                </p>
              </div>
            ) : null}
          </CardBody>
        </Card>

        <div className="space-y-5">
          <Card>
            <CardHeader
              title="How the category is decided"
              description="Documented rules, applied deterministically to recorded evidence."
            />
            <CardBody className="space-y-3 text-xs leading-relaxed text-ink-600">
              {CATEGORY_RULES.map((row) => (
                <div key={row.category}>
                  <p className="mb-1">
                    <ReliabilityCategoryBadge category={row.category} />
                  </p>
                  <p>{row.rule}</p>
                </div>
              ))}
              <p className="text-ink-500">
                No score is a probability: a HIGH category means the historical evidence for that
                slice looks adequate, not that the estimate is 90% likely to be correct.
              </p>
            </CardBody>
          </Card>

          <Card>
            <CardHeader
              title="Input out-of-distribution checks"
              description="Compared with the training distribution, per prediction."
              icon={<ShieldAlert className="size-4" aria-hidden="true" />}
            />
            <CardBody className="space-y-2 text-xs leading-relaxed text-ink-600">
              {oodData ? (
                <>
                  <p>
                    {formatNumber(oodData.known_airlines)} airlines ·{' '}
                    {formatNumber(oodData.known_routes)} directional routes ·{' '}
                    {formatNumber(oodData.known_route_airline_pairs)} route–airline pairs.
                  </p>
                  <p>
                    {formatNumber(oodData.rare_route_airline_pairs)} pairs are rare (fewer than 30
                    training rows). Rare inputs are disclosed, not rejected.
                  </p>
                  <ul className="space-y-1">
                    {Object.entries(oodData.numeric_bands).map(([name, band]) => (
                      <li key={name} className="flex justify-between gap-2">
                        <span className="text-ink-700">{name.replace(/_/g, ' ')}</span>
                        <span className="tnum text-ink-500">
                          {band.p01?.toFixed(0)} – {band.p99?.toFixed(0)}
                        </span>
                      </li>
                    ))}
                  </ul>
                  <p className="text-ink-500">{oodData.note}</p>
                </>
              ) : (
                <p>Out-of-distribution profile unavailable.</p>
              )}
            </CardBody>
          </Card>

          <Card>
            <CardHeader
              title="Hyderabad–Bangalore Business"
              description="The documented weak segment, measured on the test split."
            />
            <CardBody className="space-y-2 text-sm text-ink-700">
              {hb.phase3_reference ? (
                <p>
                  <span className="font-medium">Phase 3 reference (all cabins):</span>{' '}
                  {formatINR(hb.phase3_reference.mae)} MAE, bias{' '}
                  {formatSignedINR(hb.phase3_reference.bias)} INR, n{' '}
                  {formatNumber(hb.phase3_reference.n)}.
                </p>
              ) : null}
              {hb.business ? (
                <>
                  <p>
                    <span className="font-medium">Business only:</span> n{' '}
                    {formatNumber(hb.business.n)} · MAE {formatINR(hb.business.mae)} · bias{' '}
                    {formatSignedINR(hb.business.mean_residual)} INR ·{' '}
                    {formatPercent(hb.business.overprediction_pct, 1)} of rows over-predicted.
                  </p>
                  <p className="text-xs text-ink-500">
                    Median actual {formatINR(hb.business.actual_median)} against median estimate{' '}
                    {formatINR(hb.business.predicted_median)}. Interval coverage on this slice:{' '}
                    {formatPercent(hb.business.coverage_pct, 2)} at 80% nominal.
                  </p>
                </>
              ) : (
                <p className="text-xs text-ink-500">No Business slice recorded.</p>
              )}
              {(hb.conclusion ?? []).map((line) => (
                <p key={line} className="text-xs leading-relaxed text-ink-500">
                  {line}
                </p>
              ))}
              <p className="flex items-start gap-2 text-xs leading-relaxed text-ink-500">
                <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
                The weakness is disclosed, not fixed: no route-specific correction is active.
              </p>
            </CardBody>
          </Card>
        </div>
      </div>

      <Card>
        <CardHeader
          title="Weak segments"
          description="Routes whose measured MAE is more than 1.5× the global MAE. Reported so the estimate can be read with the right expectation."
        />
        <CardBody>
          {data.routes.weak_routes.length === 0 ? (
            <EmptyState title="No weak routes" description="Every evaluated route is within the threshold." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[460px] text-sm">
                <caption className="sr-only">Weak routes by test-split MAE</caption>
                <thead>
                  <tr className="border-b border-line text-left text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
                    <th scope="col" className="py-2 pr-3">Route</th>
                    <th scope="col" className="py-2 pr-3">n</th>
                    <th scope="col" className="py-2 pr-3">MAE</th>
                    <th scope="col" className="py-2">Bias</th>
                  </tr>
                </thead>
                <tbody>
                  {data.routes.weak_routes.map((row) => (
                    <tr key={row.route} className="border-b border-line/60 last:border-0">
                      <td className="py-2 pr-3 text-ink-700">{row.route}</td>
                      <td className="tnum py-2 pr-3 text-ink-500">{formatNumber(row.n)}</td>
                      <td className="tnum py-2 pr-3 text-ink-700">{formatINR(row.mae)}</td>
                      <td className="tnum py-2 text-ink-500">
                        {row.bias === null ? '—' : formatSignedINR(row.bias)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <p className="mt-3 flex items-start gap-2 text-xs leading-relaxed text-ink-500">
            <Badge tone="neutral">not a guarantee</Badge>
            <span>
              Sample counts and thresholds are operational rules, not statistical guarantees. Every
              number on this page comes from the recorded test-split evaluation.
            </span>
          </p>
        </CardBody>
      </Card>
    </div>
  )
}
