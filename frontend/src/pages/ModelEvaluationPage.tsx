import {
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  FlaskConical,
  Info,
  RefreshCw,
  Search,
  Telescope,
  XCircle,
} from 'lucide-react'
import { useMemo, useState, type ReactNode } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card, CardBody, CardHeader, StatCard } from '../components/ui/Card'
import { EmptyState, ErrorState, Skeleton } from '../components/ui/Feedback'
import { PageHeader } from '../components/ui/PageHeader'
import { useAsync } from '../hooks/useAsync'
import { api } from '../lib/api/endpoints'
import type {
  EvaluationAirlineRow,
  EvaluationCabinRow,
  EvaluationExperiment,
  EvaluationModel,
  EvaluationOverview,
  EvaluationRouteRow,
} from '../lib/api/types'
import { cn } from '../lib/cn'
import {
  formatINR,
  formatINRPrecise,
  formatNumber,
  formatPercent,
  formatSignedINR,
} from '../lib/format'

const ACTIVE_COLOR = '#0b62d6'
const EXPERIMENTAL_COLOR = '#94a3b8'
const ORIGINAL_COLOR = '#0b62d6'
const HGB_COLOR = '#b45309'
const CANDIDATES = [
  { key: 'hist_gradient_boosting', label: 'HistGradientBoosting' },
  { key: 'rf_tuned', label: 'Tuned Random Forest' },
  { key: 'extra_trees', label: 'Extra Trees' },
  { key: 'gradient_boosting', label: 'Gradient Boosting' },
] as const

type ModelSortKey = 'name' | 'cv_mae' | 'validation_mae' | 'test_mae' | 'test_rmse' | 'test_r2'

function formatSignedPercent(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return `${value > 0 ? '+' : ''}${value.toFixed(2)}%`
}

function formatR2(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return value.toFixed(6)
}

function formatBytes(value: number | null): string {
  if (value === null) return '—'
  return `${(value / 1_000_000).toFixed(2)} MB`
}

function StatusBadge({ model }: { model: Pick<EvaluationModel, 'approved' | 'status'> }) {
  return model.approved ? (
    <Badge tone="success" icon={<CheckCircle2 className="size-3" aria-hidden="true" />}>
      Active · approved
    </Badge>
  ) : (
    <Badge tone="warn" icon={<FlaskConical className="size-3" aria-hidden="true" />}>
      Experimental · not approved
    </Badge>
  )
}

function ChartCard({
  title,
  description,
  children,
  actions,
}: {
  title: string
  description?: string
  children: ReactNode
  actions?: ReactNode
}) {
  return (
    <Card>
      <CardHeader title={title} description={description} actions={actions} />
      <CardBody className="pt-3">{children}</CardBody>
    </Card>
  )
}

function MetricBarChart({
  models,
  metric,
  title,
  description,
  valueLabel,
  formatValue,
  domain,
}: {
  models: EvaluationModel[]
  metric: 'test_mae' | 'test_rmse' | 'test_r2' | 'cv_mae' | 'validation_mae'
  title: string
  description: string
  valueLabel: string
  formatValue: (value: number) => string
  domain?: [number | string, number | string]
}) {
  const data = models.map((model) => ({
    key: model.key,
    name: model.name,
    value: model[metric],
    active: model.approved,
  }))
  const summary = data
    .map((row) => `${row.name}: ${formatValue(row.value)}`)
    .join('; ')

  return (
    <ChartCard title={title} description={description}>
      <div
        className="h-[250px] w-full"
        role="img"
        aria-label={`${title}. ${summary}. The active model is shown in blue; experimental models are grey.`}
      >
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 8, right: 8, bottom: 48, left: 4 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e3ecf6" vertical={false} />
            <XAxis
              dataKey="name"
              interval={0}
              angle={-22}
              textAnchor="end"
              tick={{ fontSize: 10, fill: '#475569' }}
              height={62}
            />
            <YAxis
              tickFormatter={(value: number) => formatValue(value)}
              tick={{ fontSize: 10, fill: '#64748b' }}
              width={68}
              domain={domain ?? [0, 'auto']}
            />
            <Tooltip
              formatter={(value) => [formatValue(Number(value)), valueLabel]}
              contentStyle={{ borderRadius: 12, borderColor: '#dbe6f2', fontSize: 12 }}
            />
            <Bar dataKey="value" radius={[4, 4, 0, 0]} isAnimationActive={false}>
              {data.map((row) => (
                <Cell
                  key={row.key}
                  fill={row.active ? ACTIVE_COLOR : EXPERIMENTAL_COLOR}
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="sr-only">{summary}</p>
    </ChartCard>
  )
}

function ModelTable({ models }: { models: EvaluationModel[] }) {
  const [sort, setSort] = useState<ModelSortKey>('test_mae')
  const [ascending, setAscending] = useState(true)

  const sorted = useMemo(() => {
    const copy = [...models]
    copy.sort((left, right) => {
      if (sort === 'name') {
        return ascending ? left.name.localeCompare(right.name) : right.name.localeCompare(left.name)
      }
      return ascending ? left[sort] - right[sort] : right[sort] - left[sort]
    })
    return copy
  }, [models, sort, ascending])

  const headers: { key: ModelSortKey; label: string; numeric?: boolean }[] = [
    { key: 'name', label: 'Model' },
    { key: 'cv_mae', label: 'CV MAE', numeric: true },
    { key: 'validation_mae', label: 'Validation MAE', numeric: true },
    { key: 'test_mae', label: 'Test MAE', numeric: true },
    { key: 'test_rmse', label: 'Test RMSE', numeric: true },
    { key: 'test_r2', label: 'Test R²', numeric: true },
  ]

  return (
    <Card className="overflow-hidden">
      <CardHeader
        title="Five-model comparison"
        description="Sort by any metric. Lower is better for MAE/RMSE; higher is better for R². No combined score is shown because no documented composite exists."
        icon={<BarChart3 className="size-4.5" aria-hidden="true" />}
      />
      <div className="mt-4 overflow-x-auto">
        <table className="w-full min-w-[760px] border-collapse">
          <caption className="sr-only">
            Model comparison with cross-validation, validation and test metrics
          </caption>
          <thead>
            <tr className="border-y border-line bg-canvas/60">
              {headers.map((header) => (
                <th
                  key={header.key}
                  scope="col"
                  className={cn('table-head', header.numeric && 'text-right')}
                >
                  <button
                    type="button"
                    className="inline-flex items-center gap-1 hover:text-ink-900"
                    onClick={() => {
                      if (sort === header.key) setAscending((value) => !value)
                      else {
                        setSort(header.key)
                        setAscending(header.key !== 'test_r2')
                      }
                    }}
                    aria-label={`Sort by ${header.label}${sort === header.key ? (ascending ? ', ascending' : ', descending') : ''}`}
                  >
                    {header.label}
                    <span aria-hidden="true" className="text-[10px] text-ink-400">
                      {sort === header.key ? (ascending ? '▲' : '▼') : '↕'}
                    </span>
                  </button>
                </th>
              ))}
              <th scope="col" className="table-head">Status</th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((model) => (
              <tr key={model.key} className="border-b border-line/70">
                <th scope="row" className="table-cell text-left">
                  <span className="font-medium text-ink-900">{model.name}</span>
                  <span className="mt-0.5 block text-[11px] text-ink-500">{model.algorithm}</span>
                </th>
                <td className="table-cell tnum text-right">{formatINRPrecise(model.cv_mae)}</td>
                <td className="table-cell tnum text-right">
                  {formatINRPrecise(model.validation_mae)}
                </td>
                <td className="table-cell tnum text-right font-semibold text-ink-900">
                  {formatINRPrecise(model.test_mae)}
                </td>
                <td className="table-cell tnum text-right">{formatINRPrecise(model.test_rmse)}</td>
                <td className="table-cell tnum text-right">{formatR2(model.test_r2)}</td>
                <td className="table-cell">
                  <StatusBadge model={model} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="px-5 py-3 text-xs text-ink-500 sm:px-6">
        Lower MAE/RMSE is better; higher R² is better. R² is explained variance, not prediction
        accuracy, and must be read with absolute errors.
      </p>
    </Card>
  )
}

function SelectionPanel({ overview }: { overview: EvaluationOverview }) {
  const { selection, best_test_candidate: best } = overview
  return (
    <Card>
      <CardHeader
        title="Why the original Random Forest remains active"
        description="Phase 20 applied four pre-registered guards before any candidate could replace the served model. Aggregate test metrics alone were not sufficient."
        icon={<Telescope className="size-4.5" aria-hidden="true" />}
      />
      <CardBody className="space-y-5">
        <div className="rounded-xl border border-brand-200 bg-brand-50 px-4 py-3 text-sm text-ink-800">
          <p className="font-semibold">Original Random Forest is the currently active model.</p>
          <p className="mt-1 text-[13px] leading-relaxed text-ink-600">
            {overview.hgb_statement}
          </p>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          {selection.guards.map((guard) => (
            <div
              key={guard.key}
              className={cn(
                'rounded-xl border px-4 py-3',
                guard.passed
                  ? 'border-success-600/20 bg-success-50/60'
                  : 'border-warn-600/25 bg-warn-50/60',
              )}
            >
              <div className="flex items-start justify-between gap-2">
                <p className="text-[13px] font-semibold text-ink-900">{guard.label}</p>
                {guard.passed ? (
                  <CheckCircle2 className="size-4 shrink-0 text-success-600" aria-label="Threshold met by at least one candidate" />
                ) : (
                  <XCircle className="size-4 shrink-0 text-warn-600" aria-label="No candidate met this threshold" />
                )}
              </div>
              <p className="mt-1 text-xs text-ink-500">Required: {guard.threshold}</p>
              <p className="mt-1 text-xs leading-relaxed text-ink-700">{guard.evidence}</p>
            </div>
          ))}
        </div>
        <p className="text-xs leading-relaxed text-ink-500">
          A green tick means at least one candidate met that individual threshold. No candidate met
          all four: every candidate row below is marked ineligible. The selected model remains{' '}
          <span className="font-mono">{selection.selected}</span>.
        </p>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[680px] border-collapse text-sm">
            <caption className="sr-only">Phase 20 selection guard evidence per candidate</caption>
            <thead>
              <tr className="border-y border-line bg-canvas/60">
                <th scope="col" className="table-head">Candidate</th>
                <th scope="col" className="table-head text-right">Validation MAE gain</th>
                <th scope="col" className="table-head text-right">CV delta</th>
                <th scope="col" className="table-head text-right">Validation RMSE delta</th>
                <th scope="col" className="table-head text-right">Gap ratio</th>
                <th scope="col" className="table-head">Eligible</th>
              </tr>
            </thead>
            <tbody>
              {selection.candidates.map((candidate) => (
                <tr key={candidate.model} className="border-b border-line/70">
                  <th scope="row" className="table-cell text-left font-medium text-ink-900">
                    {candidate.model === 'hist_gradient_boosting'
                      ? 'HistGradientBoosting'
                      : candidate.model.replace(/_/g, ' ')}
                  </th>
                  <td className="table-cell tnum text-right">
                    {formatSignedPercent(candidate.val_improvement_pct)}
                  </td>
                  <td className="table-cell tnum text-right">
                    {formatSignedPercent(candidate.cv_delta_pct)}
                  </td>
                  <td className="table-cell tnum text-right">
                    {formatSignedPercent(candidate.rmse_delta_pct)}
                  </td>
                  <td className="table-cell tnum text-right">{candidate.gap_ratio.toFixed(4)}×</td>
                  <td className="table-cell">
                    {candidate.eligible ? (
                      <Badge tone="success">eligible</Badge>
                    ) : (
                      <Badge tone="warn">not eligible</Badge>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="rounded-xl border border-line bg-canvas/50 p-4 text-[13px] leading-relaxed text-ink-600">
          <p className="font-semibold text-ink-900">Why a small aggregate gain is not enough</p>
          <p className="mt-1">
            {best.name} has the best test MAE ({formatINRPrecise(best.test_mae)}), test RMSE and R²,
            but its validation MAE improvement was only {formatPercent(
              selection.candidates.find((row) => row.model === best.key)?.val_improvement_pct ?? null,
              4,
            )}. It also has worse median absolute percentage error ({formatPercent(best.test_mdape_pct, 2)}),
            worse P90 absolute error ({formatINRPrecise(best.test_p90_abs_error)}) and higher mean
            bias ({formatSignedINR(best.test_bias ?? 0)}) than the active model. Those regressions,
            plus the route, cabin and nonstop segments below, are why the candidate remains
            experimental.
          </p>
          <p className="mt-2">
            Cross-validation and segment performance test robustness, while the independent test
            split measures generalisation once. The test split was not used to select the model
            ({selection.test_split_used ? 'recorded otherwise' : 'recorded as not used'}).
          </p>
        </div>
      </CardBody>
    </Card>
  )
}

function SegmentToolbar({
  search,
  onSearch,
  sort,
  onSort,
  order,
  onOrder,
  sortOptions,
}: {
  search: string
  onSearch: (value: string) => void
  sort: string
  onSort: (value: string) => void
  order: 'asc' | 'desc'
  onOrder: () => void
  sortOptions: { value: string; label: string }[]
}) {
  return (
    <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
      <label className="relative min-w-0 flex-1">
        <span className="sr-only">Search</span>
        <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-ink-400" aria-hidden="true" />
        <input
          className="input pl-9"
          value={search}
          onChange={(event) => onSearch(event.target.value)}
          placeholder="Search by name…"
        />
      </label>
      <div className="flex gap-2">
        <label className="flex items-center gap-2 text-xs text-ink-500">
          Sort
          <select
            className="input w-auto py-1.5 text-xs"
            value={sort}
            onChange={(event) => onSort(event.target.value)}
            aria-label="Sort by"
          >
            {sortOptions.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
        <Button variant="secondary" size="sm" onClick={onOrder}>
          {order === 'asc' ? 'Ascending' : 'Descending'}
        </Button>
      </div>
    </div>
  )
}

function BetterBadge({ better }: { better: 'original' | 'candidate' | 'tie' }) {
  if (better === 'tie') return <Badge tone="neutral">Tie</Badge>
  return better === 'candidate' ? (
    <Badge tone="warn">Candidate</Badge>
  ) : (
    <Badge tone="brand">Original</Badge>
  )
}

function RouteTable({ rows }: { rows: EvaluationRouteRow[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[760px] border-collapse">
        <caption className="sr-only">
          Route-level test MAE for the active model and the selected experimental candidate
        </caption>
        <thead>
          <tr className="border-y border-line bg-canvas/60">
            <th scope="col" className="table-head">Route</th>
            <th scope="col" className="table-head text-right">Samples</th>
            <th scope="col" className="table-head text-right">Original MAE</th>
            <th scope="col" className="table-head text-right">Candidate MAE</th>
            <th scope="col" className="table-head text-right">Difference</th>
            <th scope="col" className="table-head">Better</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={row.level}
              className={cn(
                'border-b border-line/70',
                row.is_documented_weak_segment && 'bg-warn-50/50',
              )}
            >
              <th scope="row" className="table-cell text-left">
                <span className="font-medium text-ink-900">{row.level}</span>
                {row.is_documented_weak_segment ? (
                  <span className="mt-1 block text-[11px] font-medium text-warn-700">
                    Documented weak segment · both models over-predict
                  </span>
                ) : null}
              </th>
              <td className="table-cell tnum text-right">
                {formatNumber(row.n)}
                {row.small_sample ? (
                  <span className="mt-0.5 block text-[10px] text-warn-700">small sample</span>
                ) : null}
              </td>
              <td className="table-cell tnum text-right">{formatINRPrecise(row.baseline_mae)}</td>
              <td className="table-cell tnum text-right">{formatINRPrecise(row.candidate_mae)}</td>
              <td
                className={cn(
                  'table-cell tnum text-right font-medium',
                  row.delta_mae_pct < 0 ? 'text-success-600' : row.delta_mae_pct > 0 ? 'text-danger-600' : 'text-ink-500',
                )}
              >
                {formatSignedPercent(row.delta_mae_pct)}
              </td>
              <td className="table-cell"><BetterBadge better={row.better} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function AirlineTable({ rows }: { rows: EvaluationAirlineRow[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[700px] border-collapse">
        <caption className="sr-only">Airline-level test MAE comparison</caption>
        <thead>
          <tr className="border-y border-line bg-canvas/60">
            <th scope="col" className="table-head">Airline</th>
            <th scope="col" className="table-head text-right">Test samples</th>
            <th scope="col" className="table-head text-right">Original MAE</th>
            <th scope="col" className="table-head text-right">Candidate MAE</th>
            <th scope="col" className="table-head text-right">Error difference</th>
            <th scope="col" className="table-head">Better</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.level} className="border-b border-line/70">
              <th scope="row" className="table-cell text-left font-medium text-ink-900">
                {row.level}
                {row.small_sample ? (
                  <span className="mt-0.5 block text-[10px] text-warn-700">small sample</span>
                ) : null}
              </th>
              <td className="table-cell tnum text-right">{formatNumber(row.n)}</td>
              <td className="table-cell tnum text-right">{formatINRPrecise(row.baseline_mae)}</td>
              <td className="table-cell tnum text-right">{formatINRPrecise(row.candidate_mae)}</td>
              <td
                className={cn(
                  'table-cell tnum text-right font-medium',
                  row.delta_mae_pct < 0 ? 'text-success-600' : row.delta_mae_pct > 0 ? 'text-danger-600' : 'text-ink-500',
                )}
              >
                {formatSignedPercent(row.delta_mae_pct)}
              </td>
              <td className="table-cell"><BetterBadge better={row.better} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function CabinTable({ rows }: { rows: EvaluationCabinRow[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[760px] border-collapse">
        <caption className="sr-only">Cabin-level test metrics</caption>
        <thead>
          <tr className="border-y border-line bg-canvas/60">
            <th scope="col" className="table-head">Cabin</th>
            <th scope="col" className="table-head text-right">Test samples</th>
            <th scope="col" className="table-head text-right">Original MAE</th>
            <th scope="col" className="table-head text-right">Candidate MAE</th>
            <th scope="col" className="table-head text-right">Original RMSE</th>
            <th scope="col" className="table-head text-right">Candidate RMSE</th>
            <th scope="col" className="table-head text-right">Difference</th>
            <th scope="col" className="table-head">Better</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={row.level}
              className={cn('border-b border-line/70', row.level === 'Economy' && 'bg-warn-50/50')}
            >
              <th scope="row" className="table-cell text-left font-medium text-ink-900">
                {row.level}
              </th>
              <td className="table-cell tnum text-right">{formatNumber(row.n)}</td>
              <td className="table-cell tnum text-right">{formatINRPrecise(row.baseline_mae)}</td>
              <td className="table-cell tnum text-right">{formatINRPrecise(row.candidate_mae)}</td>
              <td className="table-cell tnum text-right">{formatINRPrecise(row.baseline_rmse)}</td>
              <td className="table-cell tnum text-right">{formatINRPrecise(row.candidate_rmse)}</td>
              <td
                className={cn(
                  'table-cell tnum text-right font-medium',
                  row.delta_mae_pct < 0 ? 'text-success-600' : row.delta_mae_pct > 0 ? 'text-danger-600' : 'text-ink-500',
                )}
              >
                {formatSignedPercent(row.delta_mae_pct)}
              </td>
              <td className="table-cell"><BetterBadge better={row.better} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Pagination({
  total,
  limit,
  offset,
  onChange,
}: {
  total: number
  limit: number
  offset: number
  onChange: (offset: number) => void
}) {
  const start = total === 0 ? 0 : offset + 1
  const end = Math.min(offset + limit, total)
  return (
    <div className="flex flex-col gap-2 border-t border-line px-5 py-3 text-xs text-ink-500 sm:flex-row sm:items-center sm:justify-between">
      <p>
        Showing {start}–{end} of {formatNumber(total)}
      </p>
      <div className="flex gap-2">
        <Button
          variant="secondary"
          size="sm"
          disabled={offset <= 0}
          onClick={() => onChange(Math.max(0, offset - limit))}
          icon={<ChevronLeft className="size-4" aria-hidden="true" />}
        >
          Previous
        </Button>
        <Button
          variant="secondary"
          size="sm"
          disabled={offset + limit >= total}
          onClick={() => onChange(offset + limit)}
        >
          Next
          <ChevronRight className="size-4" aria-hidden="true" />
        </Button>
      </div>
    </div>
  )
}

function ExperimentTable({ experiments }: { experiments: EvaluationExperiment[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[980px] border-collapse">
        <caption className="sr-only">Recorded Phase 20 experiments</caption>
        <thead>
          <tr className="border-y border-line bg-canvas/60">
            <th scope="col" className="table-head">Model</th>
            <th scope="col" className="table-head">Configuration</th>
            <th scope="col" className="table-head">CV / seed</th>
            <th scope="col" className="table-head text-right">Training</th>
            <th scope="col" className="table-head text-right">Artifact</th>
            <th scope="col" className="table-head text-right">Latency</th>
            <th scope="col" className="table-head">Result</th>
          </tr>
        </thead>
        <tbody>
          {experiments.map((experiment) => (
            <tr key={experiment.model_key} className="border-b border-line/70 align-top">
              <th scope="row" className="table-cell text-left">
                <span className="font-medium text-ink-900">{experiment.name}</span>
                <span className="mt-1 block">
                  <StatusBadge model={{ approved: experiment.status === 'active', status: experiment.status }} />
                </span>
              </th>
              <td className="table-cell max-w-[260px] text-xs text-ink-500">
                <span className="font-mono text-[11px] break-words">
                  {JSON.stringify(experiment.training_configuration)}
                </span>
                {experiment.search ? (
                  <span className="mt-1 block">
                    RandomizedSearchCV · {String(experiment.search.budget ?? '—')} iterations ·{' '}
                    {String(experiment.search.rows ?? '—')} rows
                  </span>
                ) : (
                  <span className="mt-1 block">Recorded baseline configuration</span>
                )}
              </td>
              <td className="table-cell text-xs text-ink-500">
                {experiment.cv_strategy}
                <span className="mt-1 block">seed {experiment.random_seed ?? '—'}</span>
              </td>
              <td className="table-cell tnum text-right text-xs">
                {experiment.training_seconds !== null
                  ? `${experiment.training_seconds.toFixed(2)} s`
                  : '—'}
                {experiment.search_seconds !== null ? (
                  <span className="mt-1 block text-[11px] text-ink-400">
                    search {experiment.search_seconds.toFixed(2)} s
                  </span>
                ) : null}
              </td>
              <td className="table-cell tnum text-right text-xs">{formatBytes(experiment.artifact_bytes)}</td>
              <td className="table-cell tnum text-right text-xs">
                {experiment.predict_ms_per_1000_rows !== null
                  ? `${experiment.predict_ms_per_1000_rows.toFixed(2)} ms / 1k`
                  : '—'}
              </td>
              <td className="table-cell max-w-[220px] text-xs leading-relaxed text-ink-600">
                {experiment.result}
                <span className="mt-1 block text-[11px] text-ink-400">
                  test MAE {formatINRPrecise(experiment.test_mae)}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function ModelEvaluationPage() {
  const [modelCandidate, setModelCandidate] = useState<string>('hist_gradient_boosting')
  const [routeSearch, setRouteSearch] = useState('')
  const [routeSort, setRouteSort] = useState('difference')
  const [routeOrder, setRouteOrder] = useState<'asc' | 'desc'>('desc')
  const [routeOffset, setRouteOffset] = useState(0)

  const [airlineSearch, setAirlineSearch] = useState('')
  const [airlineSort, setAirlineSort] = useState('difference')
  const [airlineOrder, setAirlineOrder] = useState<'asc' | 'desc'>('desc')
  const [airlineOffset, setAirlineOffset] = useState(0)

  const overview = useAsync((signal) => api.modelEvaluationOverview({ signal }), [])
  const models = useAsync((signal) => api.modelEvaluationModels({ signal }), [])
  const comparison = useAsync((signal) => api.modelEvaluationComparison({ signal }), [])
  const routes = useAsync(
    (signal) =>
      api.modelEvaluationRoutes(
        {
          candidate: modelCandidate,
          search: routeSearch || undefined,
          sort: routeSort,
          order: routeOrder,
          limit: 8,
          offset: routeOffset,
        },
        { signal },
      ),
    [modelCandidate, routeSearch, routeSort, routeOrder, routeOffset],
  )
  const airlines = useAsync(
    (signal) =>
      api.modelEvaluationAirlines(
        {
          candidate: modelCandidate,
          search: airlineSearch || undefined,
          sort: airlineSort,
          order: airlineOrder,
          limit: 8,
          offset: airlineOffset,
        },
        { signal },
      ),
    [modelCandidate, airlineSearch, airlineSort, airlineOrder, airlineOffset],
  )
  const cabins = useAsync(
    (signal) => api.modelEvaluationCabins({ candidate: modelCandidate }, { signal }),
    [modelCandidate],
  )
  const residuals = useAsync((signal) => api.modelEvaluationResiduals({ signal }), [])
  const experiments = useAsync((signal) => api.modelEvaluationExperiments({ signal }), [])
  const limitations = useAsync((signal) => api.modelEvaluationLimitations({ signal }), [])

  const reloadAll = () => {
    overview.reload()
    models.reload()
    comparison.reload()
    routes.reload()
    airlines.reload()
    cabins.reload()
    residuals.reload()
    experiments.reload()
    limitations.reload()
  }

  const decileData = useMemo(() => {
    const rows = residuals.data?.error_by_actual_price_decile ?? []
    const deciles = Array.from(new Set(rows.map((row) => row.actual_decile))).sort((a, b) => a - b)
    return deciles.map((decile) => {
      const original = rows.find(
        (row) => row.actual_decile === decile && row.model === 'original_random_forest',
      )
      const hgb = rows.find(
        (row) => row.actual_decile === decile && row.model === 'hist_gradient_boosting',
      )
      return {
        decile: `D${decile + 1}`,
        original: original?.mae ?? 0,
        hist_gradient_boosting: hgb?.mae ?? 0,
      }
    })
  }, [residuals.data])

  const percentileData = (residuals.data?.percentiles ?? []).map((row) => ({
    name:
      row.model === 'original_random_forest'
        ? 'Original RF'
        : row.model === 'hist_gradient_boosting'
          ? 'HGB'
          : row.model.replace(/_/g, ' '),
    p90: row.p90_abs ?? 0,
    p99: row.p99_abs ?? 0,
  }))

  const baselineResidual = residuals.data?.by_model.original_random_forest
  const hgbResidual = residuals.data?.by_model.hist_gradient_boosting

  const loadingOverview = overview.loading && !overview.data

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Phase 20 · model evaluation"
        title="Model evaluation dashboard"
        description="A read-only view of the Phase 20 experiments: five models, four pre-registered selection guards, route/airline/cabin errors and residual evidence. No request trains or replaces a model."
        actions={
          <Button
            variant="secondary"
            onClick={reloadAll}
            loading={overview.loading || models.loading}
            icon={<RefreshCw className="size-4" aria-hidden="true" />}
          >
            Refresh evidence
          </Button>
        }
      />

      <div className="rounded-xl border border-brand-200 bg-brand-50 px-4 py-3 text-sm text-ink-800">
        <p className="flex items-center gap-2 font-semibold">
          <Info className="size-4 text-brand-700" aria-hidden="true" />
          Original Random Forest is the currently active model.
        </p>
        <p className="mt-1 text-[13px] leading-relaxed text-ink-600">
          HistGradientBoosting achieved better aggregate test metrics but was not approved because
          its improvements were inconsistent across important validation and segment results.
        </p>
      </div>

      {loadingOverview ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4" aria-busy="true">
          {Array.from({ length: 4 }).map((_, index) => (
            <Skeleton key={index} className="h-32" />
          ))}
          <span className="sr-only">Loading the Phase 20 evaluation overview…</span>
        </div>
      ) : overview.error ? (
        <ErrorState error={overview.error} onRetry={overview.reload} />
      ) : overview.data ? (
        <>
          <section aria-labelledby="evaluation-overview-heading" className="space-y-4">
            <div className="flex items-end justify-between gap-3">
              <div>
                <h2 id="evaluation-overview-heading" className="text-lg font-semibold text-ink-900">
                  Experiment snapshot
                </h2>
                <p className="mt-1 text-sm text-ink-500">
                  All values are recorded from Phase 20; nothing here is recomputed by the browser.
                </p>
              </div>
              <Badge tone="neutral">source: Phase 20 evidence</Badge>
            </div>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard
                label="Active model"
                value={overview.data.active_model.name}
                hint={overview.data.active_model.algorithm}
                tone="brand"
              />
              <StatCard
                label="Original test MAE"
                value={formatINR(overview.data.active_model.test_mae)}
                hint={`RMSE ${formatINR(overview.data.active_model.test_rmse)}`}
              />
              <StatCard
                label="Original test R²"
                value={formatR2(overview.data.active_model.test_r2)}
                hint="Explained variance, not accuracy"
              />
              <StatCard
                label="Candidates evaluated"
                value={`${overview.data.experimental_candidate_count} experimental`}
                hint={`${overview.data.evaluated_model_count} models in total`}
              />
            </div>
            <Card>
              <CardBody className="grid gap-4 sm:grid-cols-2">
                <div>
                  <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
                    Best aggregate test candidate
                  </p>
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    <p className="text-lg font-semibold text-ink-900">
                      {overview.data.best_test_candidate.name}
                    </p>
                    <Badge tone="warn">not approved · experimental</Badge>
                  </div>
                  <p className="mt-1 text-xs leading-relaxed text-ink-500">
                    Test MAE {formatINRPrecise(overview.data.best_test_candidate.test_mae)} · RMSE{' '}
                    {formatINRPrecise(overview.data.best_test_candidate.test_rmse)} · R²{' '}
                    {formatR2(overview.data.best_test_candidate.test_r2)}. Better aggregate test
                    numbers do not override the selection guards.
                  </p>
                </div>
                <div>
                  <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
                    Approval status
                  </p>
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    <Badge tone="success">Original Random Forest · active</Badge>
                    <Badge tone="neutral">
                      {overview.data.candidate_count} candidates · 0 approved
                    </Badge>
                  </div>
                  <p className="mt-1 text-xs leading-relaxed text-ink-500">
                    The Phase 20 selection record kept{' '}
                    <span className="font-mono">{overview.data.approved_model_key}</span>. No
                    candidate was activated.
                  </p>
                </div>
              </CardBody>
            </Card>
          </section>

          <SelectionPanel overview={overview.data} />
        </>
      ) : null}

      <section aria-labelledby="comparison-heading" className="space-y-4">
        <div>
          <h2 id="comparison-heading" className="text-lg font-semibold text-ink-900">
            Metric comparison
          </h2>
          <p className="mt-1 text-sm text-ink-500">
            Compare each metric on its own scale. Validation and test results are kept separate.
          </p>
        </div>

        {comparison.loading && !comparison.data ? (
          <div className="grid gap-5 lg:grid-cols-2" aria-busy="true">
            {Array.from({ length: 4 }).map((_, index) => (
              <Skeleton key={index} className="h-80" />
            ))}
          </div>
        ) : comparison.error ? (
          <ErrorState error={comparison.error} onRetry={comparison.reload} />
        ) : comparison.data ? (
          <div className="grid gap-5 lg:grid-cols-2">
            <MetricBarChart
              models={comparison.data.models}
              metric="test_mae"
              title="Test MAE"
              description="Lower is better. Mean absolute error in rupees on the independent test split."
              valueLabel="Test MAE"
              formatValue={formatINR}
            />
            <MetricBarChart
              models={comparison.data.models}
              metric="test_rmse"
              title="Test RMSE"
              description="Lower is better. RMSE penalises larger errors more heavily than MAE."
              valueLabel="Test RMSE"
              formatValue={formatINR}
            />
            <MetricBarChart
              models={comparison.data.models}
              metric="test_r2"
              title="Test R²"
              description="Higher is better. R² is explained variance, not prediction accuracy."
              valueLabel="Test R²"
              formatValue={formatR2}
              domain={[0.94, 0.96]}
            />
            <MetricBarChart
              models={comparison.data.models}
              metric="cv_mae"
              title="Cross-validation MAE"
              description="Lower is better. Grouped cross-validation, used before the independent test split."
              valueLabel="CV MAE"
              formatValue={formatINR}
            />
            <MetricBarChart
              models={comparison.data.models}
              metric="validation_mae"
              title="Validation MAE"
              description="Lower is better. The selection guard uses validation MAE, separately from test results."
              valueLabel="Validation MAE"
              formatValue={formatINR}
            />
          </div>
        ) : null}
      </section>

      {models.loading && !models.data ? (
        <Skeleton className="h-80" />
      ) : models.error ? (
        <ErrorState error={models.error} onRetry={models.reload} />
      ) : models.data ? (
        <ModelTable models={models.data.models} />
      ) : null}

      <section aria-labelledby="segments-heading" className="space-y-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h2 id="segments-heading" className="text-lg font-semibold text-ink-900">
              Route, airline and cabin analysis
            </h2>
            <p className="mt-1 max-w-3xl text-sm text-ink-500">
              Compare the active model with one recorded experimental candidate. The candidate is
              used only for this read-only comparison; it is never activated here.
            </p>
          </div>
          <label className="flex items-center gap-2 text-xs text-ink-500">
            Compare with
            <select
              className="input w-auto py-1.5 text-xs"
              value={modelCandidate}
              onChange={(event) => {
                setModelCandidate(event.target.value)
                setRouteOffset(0)
                setAirlineOffset(0)
              }}
              aria-label="Experimental candidate to compare"
            >
              {CANDIDATES.map((candidate) => (
                <option key={candidate.key} value={candidate.key}>
                  {candidate.label}
                </option>
              ))}
            </select>
          </label>
        </div>

        <Card className="overflow-hidden">
          <CardHeader
            title="Route-wise performance"
            description="Recorded test-split segment metrics. Positive difference means the candidate has higher MAE; negative means it is lower."
            icon={<BarChart3 className="size-4.5" aria-hidden="true" />}
          />
          <CardBody className="space-y-3 pt-3">
            <SegmentToolbar
              search={routeSearch}
              onSearch={(value) => {
                setRouteSearch(value)
                setRouteOffset(0)
              }}
              sort={routeSort}
              onSort={(value) => {
                setRouteSort(value)
                setRouteOffset(0)
              }}
              order={routeOrder}
              onOrder={() => setRouteOrder((value) => (value === 'asc' ? 'desc' : 'asc'))}
              sortOptions={[
                { value: 'difference', label: 'Difference' },
                { value: 'route', label: 'Route' },
                { value: 'samples', label: 'Samples' },
                { value: 'baseline_mae', label: 'Original MAE' },
                { value: 'candidate_mae', label: 'Candidate MAE' },
              ]}
            />
            {routes.loading && !routes.data ? (
              <div className="space-y-2" aria-busy="true">
                {Array.from({ length: 5 }).map((_, index) => (
                  <Skeleton key={index} className="h-10" />
                ))}
              </div>
            ) : routes.error ? (
              <ErrorState error={routes.error} onRetry={routes.reload} compact />
            ) : routes.data && routes.data.items.length > 0 ? (
              <>
                <RouteTable rows={routes.data.items} />
                <Pagination
                  total={routes.data.total}
                  limit={routes.data.limit}
                  offset={routes.data.offset}
                  onChange={setRouteOffset}
                />
              </>
            ) : routes.data ? (
              <EmptyState
                title="No route matches that search"
                description="Only routes recorded in the Phase 20 segment evidence are available. Clear the search to see all routes."
              />
            ) : null}
            <p className="text-xs leading-relaxed text-ink-500">
              Hyderabad–Bangalore is highlighted because Phase 20 documents it as a weak route for
              both models. Sample-size warnings appear when a segment has fewer than 50 test rows.
            </p>
          </CardBody>
        </Card>

        <Card className="overflow-hidden">
          <CardHeader
            title="Airline-wise performance"
            description="Airline rows describe model error on the test split, not airline pricing behaviour."
            icon={<BarChart3 className="size-4.5" aria-hidden="true" />}
          />
          <CardBody className="space-y-3 pt-3">
            <SegmentToolbar
              search={airlineSearch}
              onSearch={(value) => {
                setAirlineSearch(value)
                setAirlineOffset(0)
              }}
              sort={airlineSort}
              onSort={(value) => {
                setAirlineSort(value)
                setAirlineOffset(0)
              }}
              order={airlineOrder}
              onOrder={() => setAirlineOrder((value) => (value === 'asc' ? 'desc' : 'asc'))}
              sortOptions={[
                { value: 'difference', label: 'Difference' },
                { value: 'airline', label: 'Airline' },
                { value: 'samples', label: 'Samples' },
                { value: 'baseline_mae', label: 'Original MAE' },
                { value: 'candidate_mae', label: 'Candidate MAE' },
              ]}
            />
            {airlines.loading && !airlines.data ? (
              <div className="space-y-2" aria-busy="true">
                {Array.from({ length: 4 }).map((_, index) => (
                  <Skeleton key={index} className="h-10" />
                ))}
              </div>
            ) : airlines.error ? (
              <ErrorState error={airlines.error} onRetry={airlines.reload} compact />
            ) : airlines.data && airlines.data.items.length > 0 ? (
              <>
                <AirlineTable rows={airlines.data.items} />
                <Pagination
                  total={airlines.data.total}
                  limit={airlines.data.limit}
                  offset={airlines.data.offset}
                  onChange={setAirlineOffset}
                />
              </>
            ) : airlines.data ? (
              <EmptyState
                title="No airline matches that search"
                description="Only airlines present in the recorded Phase 20 segment evidence are available."
              />
            ) : null}
          </CardBody>
        </Card>

        <Card className="overflow-hidden">
          <CardHeader
            title="Cabin-wise performance"
            description="Economy and Business are kept separate. Segment regressions are shown, not hidden."
            icon={<BarChart3 className="size-4.5" aria-hidden="true" />}
          />
          <CardBody className="space-y-3 pt-3">
            {cabins.loading && !cabins.data ? (
              <Skeleton className="h-32" />
            ) : cabins.error ? (
              <ErrorState error={cabins.error} onRetry={cabins.reload} compact />
            ) : cabins.data && cabins.data.items.length > 0 ? (
              <>
                <CabinTable rows={cabins.data.items} />
                {cabins.data.economy_regression_pct !== null ? (
                  <div className="flex gap-2 rounded-xl border border-warn-600/25 bg-warn-50 px-4 py-3 text-[13px] leading-relaxed text-ink-700">
                    <AlertTriangle className="mt-0.5 size-4 shrink-0 text-warn-600" aria-hidden="true" />
                    <p>
                      Under {cabins.data.candidate_name}, Economy MAE changes by{' '}
                      <strong>{formatSignedPercent(cabins.data.economy_regression_pct)}</strong> versus
                      the active model. This is a recorded segment regression and part of why the
                      candidate remains experimental.
                    </p>
                  </div>
                ) : null}
              </>
            ) : cabins.data ? (
              <EmptyState title="No cabin results recorded" description="Phase 20 did not persist cabin-level rows for this candidate." />
            ) : null}
          </CardBody>
        </Card>
      </section>

      <section aria-labelledby="residuals-heading" className="space-y-4">
        <div>
          <h2 id="residuals-heading" className="text-lg font-semibold text-ink-900">
            Residual and error analysis
          </h2>
          <p className="mt-1 max-w-3xl text-sm text-ink-500">
            Positive residual means the prediction was above the actual fare (over-prediction);
            negative means under-prediction. Only aggregate residual evidence recorded in Phase 20 is
            displayed.
          </p>
        </div>

        {residuals.loading && !residuals.data ? (
          <Skeleton className="h-80" />
        ) : residuals.error ? (
          <ErrorState error={residuals.error} onRetry={residuals.reload} />
        ) : residuals.data ? (
          <>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard
                label="Original median abs. error"
                value={baselineResidual ? formatINR(Number(baselineResidual.median_absolute_error)) : '—'}
                hint={`${formatNumber(residuals.data.test_rows)} test rows`}
              />
              <StatCard
                label="Original P90 abs. error"
                value={baselineResidual ? formatINR(Number(baselineResidual.p90_abs_error)) : '—'}
                hint="90% of absolute errors are below this"
              />
              <StatCard
                label="Original mean bias"
                value={baselineResidual ? formatSignedINR(Number(baselineResidual.bias_mean_error)) : '—'}
                hint="positive = over-prediction"
              />
              <StatCard
                label="HGB mean bias"
                value={hgbResidual ? formatSignedINR(Number(hgbResidual.bias_mean_error)) : '—'}
                hint="experimental candidate"
              />
            </div>

            <div className="grid gap-5 lg:grid-cols-2">
              <ChartCard
                title="Absolute-error percentiles"
                description="Recorded P90 and P99 absolute errors. Lower is better."
              >
                <div
                  className="h-[270px] w-full"
                  role="img"
                  aria-label={`Absolute error percentiles. ${percentileData.map((row) => `${row.name}: P90 ${formatINR(row.p90)}, P99 ${formatINR(row.p99)}`).join('; ')}.`}
                >
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={percentileData} margin={{ top: 8, right: 8, bottom: 32, left: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e3ecf6" vertical={false} />
                      <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#475569' }} interval={0} angle={-15} textAnchor="end" height={44} />
                      <YAxis tickFormatter={(value: number) => formatINR(value)} tick={{ fontSize: 10, fill: '#64748b' }} width={64} />
                      <Tooltip formatter={(value) => formatINR(Number(value))} contentStyle={{ borderRadius: 12, borderColor: '#dbe6f2', fontSize: 12 }} />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      <Bar dataKey="p90" name="P90 abs. error" fill={ORIGINAL_COLOR} radius={[3, 3, 0, 0]} isAnimationActive={false} />
                      <Bar dataKey="p99" name="P99 abs. error" fill={HGB_COLOR} radius={[3, 3, 0, 0]} isAnimationActive={false} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>

              <ChartCard
                title="Error by actual price decile"
                description="Mean absolute error in each actual-fare decile, original Random Forest versus HistGradientBoosting."
              >
                <div
                  className="h-[270px] w-full"
                  role="img"
                  aria-label="Mean absolute error by actual price decile for the original Random Forest and HistGradientBoosting."
                >
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={decileData} margin={{ top: 8, right: 8, bottom: 24, left: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e3ecf6" vertical={false} />
                      <XAxis dataKey="decile" tick={{ fontSize: 10, fill: '#475569' }} />
                      <YAxis tickFormatter={(value: number) => formatINR(value)} tick={{ fontSize: 10, fill: '#64748b' }} width={64} />
                      <Tooltip formatter={(value) => formatINR(Number(value))} contentStyle={{ borderRadius: 12, borderColor: '#dbe6f2', fontSize: 12 }} />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      <Bar dataKey="original" name="Original RF" fill={ORIGINAL_COLOR} radius={[3, 3, 0, 0]} isAnimationActive={false} />
                      <Bar dataKey="hist_gradient_boosting" name="HGB (experimental)" fill={HGB_COLOR} radius={[3, 3, 0, 0]} isAnimationActive={false} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>
            </div>

            <div className="grid gap-5 lg:grid-cols-2">
              {[
                {
                  title: 'Residual distribution histogram',
                  reason: residuals.data.histogram_reason,
                },
                {
                  title: 'Actual versus predicted',
                  reason: residuals.data.actual_vs_predicted_reason,
                },
              ].map((item) => (
                <Card key={item.title}>
                  <CardHeader title={item.title} />
                  <CardBody className="pt-3">
                    <div className="flex gap-2 rounded-xl border border-dashed border-line-strong bg-canvas/50 px-4 py-4 text-[13px] leading-relaxed text-ink-500">
                      <Info className="mt-0.5 size-4 shrink-0 text-ink-400" aria-hidden="true" />
                      <div>
                        <p className="font-medium text-ink-700">Unavailable in this evidence set</p>
                        <p className="mt-1">{item.reason}</p>
                      </div>
                    </div>
                  </CardBody>
                </Card>
              ))}
            </div>

            {residuals.data.weak_segment.length > 0 ? (
              <Card>
                <CardHeader
                  title="Documented weak segment"
                  description="Hyderabad–Bangalore Business, where both models over-predict by a large margin."
                />
                <CardBody className="pt-3">
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[520px] border-collapse">
                      <caption className="sr-only">Weak-segment residual evidence</caption>
                      <thead>
                        <tr className="border-y border-line bg-canvas/60">
                          <th scope="col" className="table-head">Model</th>
                          <th scope="col" className="table-head text-right">Rows</th>
                          <th scope="col" className="table-head text-right">MAE</th>
                          <th scope="col" className="table-head text-right">RMSE</th>
                          <th scope="col" className="table-head text-right">Mean bias</th>
                        </tr>
                      </thead>
                      <tbody>
                        {residuals.data.weak_segment.map((row) => (
                          <tr key={row.model} className="border-b border-line/70">
                            <th scope="row" className="table-cell text-left font-medium text-ink-900">
                              {row.model === 'original_random_forest'
                                ? 'Original Random Forest'
                                : row.model === 'hist_gradient_boosting'
                                  ? 'HistGradientBoosting'
                                  : row.model.replace(/_/g, ' ')}
                            </th>
                            <td className="table-cell tnum text-right">{formatNumber(row.n)}</td>
                            <td className="table-cell tnum text-right">{formatINRPrecise(row.mae)}</td>
                            <td className="table-cell tnum text-right">{formatINRPrecise(row.rmse)}</td>
                            <td className="table-cell tnum text-right text-danger-600">{formatSignedINR(row.bias)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </CardBody>
              </Card>
            ) : null}
          </>
        ) : null}
      </section>

      <section aria-labelledby="experiments-heading" className="space-y-4">
        <div>
          <h2 id="experiments-heading" className="text-lg font-semibold text-ink-900">
            Recorded experiment history
          </h2>
          <p className="mt-1 max-w-3xl text-sm text-ink-500">
            These are recorded Phase 20 experiments, not live training history. Opening this page
            does not run training or load a candidate model.
          </p>
        </div>
        {experiments.loading && !experiments.data ? (
          <Skeleton className="h-80" />
        ) : experiments.error ? (
          <ErrorState error={experiments.error} onRetry={experiments.reload} />
        ) : experiments.data ? (
          <Card className="overflow-hidden">
            <CardHeader
              title="Five recorded runs"
              description="Training configuration, grouped CV, seed, durations, artifact size and prediction latency from Phase 20."
            />
            <div className="mt-4">
              <ExperimentTable experiments={experiments.data.experiments} />
            </div>
          </Card>
        ) : null}
      </section>

      <section aria-labelledby="limitations-heading" className="space-y-4">
        <div>
          <h2 id="limitations-heading" className="text-lg font-semibold text-ink-900">
            Dataset and evaluation limitations
          </h2>
          <p className="mt-1 max-w-3xl text-sm text-ink-500">
            Read these before treating the test metrics as production validation.
          </p>
        </div>
        {limitations.loading && !limitations.data ? (
          <Skeleton className="h-64" />
        ) : limitations.error ? (
          <ErrorState error={limitations.error} onRetry={limitations.reload} />
        ) : limitations.data ? (
          <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
            <Card>
              <CardHeader title="Dataset facts" description="Recorded in the Phase 20 dataset audit." />
              <CardBody className="pt-3">
                <dl className="grid grid-cols-2 gap-4 text-sm">
                  <DatasetFact label="Rows" value={formatNumber(Number(limitations.data.dataset.rows ?? 0))} />
                  <DatasetFact label="Raw columns" value={String(limitations.data.dataset.raw_columns ?? '—')} />
                  <DatasetFact label="Model features" value={String(limitations.data.dataset.model_features ?? '—')} />
                  <DatasetFact label="Transformed columns" value={String(limitations.data.dataset.transformed_columns ?? '—')} />
                  <DatasetFact label="Independent test rows" value={formatNumber(Number(limitations.data.dataset.test_rows ?? 0))} />
                  <DatasetFact label="Group overlap" value={String(limitations.data.dataset.group_overlap ?? '—')} />
                  <DatasetFact label="Missing cells" value={String(limitations.data.dataset.missing_cells ?? '—')} />
                  <DatasetFact label="Duplicate rows" value={String(limitations.data.dataset.duplicate_rows ?? '—')} />
                </dl>
                <div className="mt-4 rounded-lg border border-line bg-canvas/50 px-3 py-2">
                  <p className="text-[10px] font-semibold tracking-wider text-ink-500 uppercase">
                    Dataset fingerprint (SHA-256)
                  </p>
                  <p className="mt-1 font-mono text-[11px] break-all text-ink-700">
                    {String(limitations.data.dataset.fingerprint ?? '—')}
                  </p>
                </div>
                <p className="mt-3 text-xs leading-relaxed text-ink-500">
                  Split: {String(limitations.data.dataset.split ?? '—')} · group-disjoint · test set
                  not used for selection: {String(limitations.data.evaluation.test_set_used_for_selection)}.
                </p>
              </CardBody>
            </Card>
            <Card>
              <CardHeader title="Limitations" description="The dashboard does not claim more than this evidence supports." />
              <CardBody className="pt-3">
                <ul className="space-y-2 text-[13px] leading-relaxed text-ink-600">
                  {limitations.data.limitations.map((item) => (
                    <li key={item} className="flex gap-2">
                      <span className="mt-1 size-1.5 shrink-0 rounded-full bg-brand-500" aria-hidden="true" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
                <p className="mt-4 border-t border-line pt-3 text-[11px] leading-relaxed text-ink-400">
                  Recorded sources: {limitations.data.source_references.join(' · ')}.
                </p>
              </CardBody>
            </Card>
          </div>
        ) : null}
      </section>
    </div>
  )
}

function DatasetFact({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">{label}</dt>
      <dd className="tnum mt-0.5 font-medium break-words text-ink-900">{value}</dd>
    </div>
  )
}
