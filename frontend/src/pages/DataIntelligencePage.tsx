import { AlertTriangle, CheckCircle2, Database, FileSpreadsheet, History, Upload } from 'lucide-react'
import { useState } from 'react'

import { Alert } from '../components/ui/Alert'
import { Badge, StatusDot } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card, CardBody, CardHeader, StatCard } from '../components/ui/Card'
import { SelectField, TextField } from '../components/ui/Field'
import { EmptyState, Skeleton } from '../components/ui/Feedback'
import { PageHeader } from '../components/ui/PageHeader'
import { useAsync } from '../hooks/useAsync'
import { ApiError } from '../lib/api/client'
import { api } from '../lib/api/endpoints'
import type {
  DataProvidersResponse,
  DataQualitySummary,
  FareHistory,
  FareObservations,
  IngestionCounts,
  IngestionImport,
  IngestionIssue,
  IngestionPreview,
} from '../lib/api/types'
import { formatINRPrecise, formatNumber, formatRelative } from '../lib/format'

const CLASSIFICATION_LABEL = 'Imported historical record · not a live fare'

const STATUS_TONE: Record<string, 'success' | 'warn' | 'danger' | 'neutral'> = {
  accepted: 'success',
  warning: 'warn',
  rejected: 'danger',
  duplicate: 'neutral',
  completed: 'success',
  completed_with_rejections: 'warn',
  preview: 'neutral',
  failed: 'danger',
}

const STATUS_DOT: Record<string, 'success' | 'warn' | 'danger' | 'neutral'> = {
  accepted: 'success',
  warning: 'warn',
  rejected: 'danger',
  duplicate: 'neutral',
  completed: 'success',
  completed_with_rejections: 'warn',
  preview: 'neutral',
  failed: 'danger',
}

function CountsRow({ counts }: { counts: IngestionCounts }) {
  const items = [
    { label: 'Total rows', value: counts.total_rows },
    { label: 'Accepted', value: counts.accepted_rows },
    { label: 'Warning', value: counts.warning_rows },
    { label: 'Rejected', value: counts.rejected_rows },
    { label: 'Duplicate', value: counts.duplicate_rows },
    { label: 'Stored', value: counts.inserted_rows },
  ]
  return (
    <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
      {items.map((item) => (
        <div key={item.label} className="rounded-xl border border-line bg-canvas/60 px-3 py-2">
          <dt className="text-[11px] font-medium tracking-wide text-ink-500 uppercase">
            {item.label}
          </dt>
          <dd className="tnum mt-0.5 text-base font-semibold text-ink-900">
            {formatNumber(item.value)}
          </dd>
        </div>
      ))}
    </dl>
  )
}

function IssueTable({ issues, truncated }: { issues: IngestionIssue[]; truncated: boolean }) {
  if (issues.length === 0) {
    return (
      <p className="rounded-xl border border-success-600/20 bg-success-50 px-3.5 py-3 text-[13px] text-ink-700">
        No row-level problems were found in this file.
      </p>
    )
  }
  return (
    <div className="space-y-2">
      <div className="max-h-72 overflow-auto rounded-xl border border-line">
        <table className="w-full border-collapse text-[13px]">
          <caption className="sr-only">Row-level validation findings</caption>
          <thead className="sticky top-0 bg-canvas/95">
            <tr className="border-b border-line">
              <th scope="col" className="table-head">Row</th>
              <th scope="col" className="table-head">Severity</th>
              <th scope="col" className="table-head">Code</th>
              <th scope="col" className="table-head">Field</th>
              <th scope="col" className="table-head">Message</th>
            </tr>
          </thead>
          <tbody>
            {issues.map((issue, index) => (
              <tr key={`${issue.row_number}-${issue.code}-${index}`} className="border-b border-line/70">
                <td className="table-cell tnum">{issue.source_row}</td>
                <td className="table-cell">
                  <Badge tone={issue.severity === 'rejected' ? 'danger' : 'warn'}>
                    {issue.severity}
                  </Badge>
                </td>
                <td className="table-cell font-mono text-[11px]">{issue.code}</td>
                <td className="table-cell">{issue.field ?? '—'}</td>
                <td className="table-cell text-ink-600">{issue.message}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {truncated ? (
        <p className="text-xs text-ink-500">
          Only the first findings are shown; the full report is stored with the job.
        </p>
      ) : null}
    </div>
  )
}

function ProvidersCard({ data }: { data: DataProvidersResponse }) {
  return (
    <Card>
      <CardHeader
        title="Data source status"
        description="Which fare sources this deployment can actually read."
        icon={<Database className="size-4" aria-hidden="true" />}
      />
      <CardBody className="space-y-3 pt-4">
        {!data.live_data_available ? (
          <Alert tone="info" title="Provider configuration">
            {data.message}
          </Alert>
        ) : null}
        <ul className="space-y-2">
          {data.providers.map((provider) => (
            <li
              key={provider.provider_id}
              className="rounded-xl border border-line bg-canvas/50 px-3.5 py-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <StatusDot tone={provider.available ? 'success' : 'neutral'} />
                  <span className="text-[13px] font-medium text-ink-900">{provider.label}</span>
                </div>
                <Badge tone={provider.available ? 'success' : 'neutral'}>
                  {provider.kind === 'file_upload' ? 'file upload' : provider.live_data ? 'live' : 'disabled'}
                </Badge>
              </div>
              <p className="mt-1.5 text-[12px] leading-relaxed text-ink-500">{provider.reason}</p>
              {provider.required_credentials.length > 0 ? (
                <p className="mt-1.5 font-mono text-[11px] text-ink-400">
                  required: {provider.required_credentials.join(', ')}
                </p>
              ) : null}
            </li>
          ))}
        </ul>
      </CardBody>
    </Card>
  )
}

function ImportPanel({
  onStored,
}: {
  onStored: () => void
}) {
  const [file, setFile] = useState<File | null>(null)
  const [provider, setProvider] = useState('')
  const [preview, setPreview] = useState<IngestionPreview | null>(null)
  const [imported, setImported] = useState<IngestionImport | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [busy, setBusy] = useState<'preview' | 'import' | null>(null)

  const reset = () => {
    setPreview(null)
    setImported(null)
    setError(null)
  }

  const runPreview = async () => {
    if (!file) return
    setBusy('preview')
    setError(null)
    setImported(null)
    try {
      setPreview(await api.dataPreview(file, provider || null))
    } catch (caught) {
      setPreview(null)
      setError(caught instanceof ApiError ? caught : null)
    } finally {
      setBusy(null)
    }
  }

  const runImport = async () => {
    if (!file) return
    setBusy('import')
    setError(null)
    try {
      setImported(await api.dataImport(file, provider || null))
      onStored()
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : null)
    } finally {
      setBusy(null)
    }
  }

  return (
    <Card>
      <CardHeader
        title="Import fare observations"
        description="CSV or XLSX. The file is parsed in memory; nothing is written until you import."
        icon={<Upload className="size-4" aria-hidden="true" />}
      />
      <CardBody className="space-y-4 pt-4">
        <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_220px]">
          <div className="min-w-0">
            <label htmlFor="observation-file" className="field-label">
              Observation file
            </label>
            <input
              id="observation-file"
              type="file"
              accept=".csv,.xlsx"
              className="input file:mr-3 file:rounded-md file:border-0 file:bg-canvas file:px-2 file:py-1 file:text-[12px]"
              onChange={(event) => {
                setFile(event.target.files?.[0] ?? null)
                reset()
              }}
            />
            <p className="field-hint">
              Required columns: origin, destination, airline, cabin_class, observed_fare, currency,
              observation_timestamp_utc.
            </p>
          </div>
          <SelectField
            label="Provider"
            value={provider}
            onChange={(event) => setProvider(event.target.value)}
            hint="Detected from the extension when empty."
            options={[
              { value: '', label: 'Detect from file' },
              { value: 'csv_upload', label: 'CSV file upload' },
              { value: 'xlsx_upload', label: 'XLSX workbook upload' },
            ]}
          />
        </div>

        <div className="flex flex-wrap gap-2">
          <Button type="button" onClick={runPreview} disabled={!file || busy !== null}>
            {busy === 'preview' ? 'Validating…' : 'Validate (preview)'}
          </Button>
          <Button
            type="button"
            variant="secondary"
            onClick={runImport}
            disabled={!file || busy !== null}
          >
            {busy === 'import' ? 'Importing…' : 'Import accepted rows'}
          </Button>
        </div>

        {error ? (
          <Alert tone="danger" title="The file could not be processed">
            {error.message}
          </Alert>
        ) : null}

        {imported ? (
          <Alert tone="success" title="Import complete" live>
            {formatNumber(imported.inserted_rows)} row(s) stored.{' '}
            {formatNumber(imported.validation.rejected_rows)} rejected and{' '}
            {formatNumber(imported.validation.duplicate_rows)} duplicate. {imported.disclaimer}
          </Alert>
        ) : null}

        {preview ? (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="neutral">preview only — nothing stored</Badge>
              <span className="text-[12px] text-ink-500">
                {preview.filename} · {preview.file_format.toUpperCase()} ·{' '}
                {formatNumber(preview.size_bytes)} bytes
              </span>
              {!preview.catalogue_checks_available ? (
                <Badge tone="warn">catalogue checks unavailable</Badge>
              ) : null}
            </div>

            <CountsRow counts={preview.validation} />

            {preview.mapping.warnings.length > 0 ? (
              <ul className="space-y-1 text-[12px] text-ink-600">
                {preview.mapping.warnings.map((warning) => (
                  <li key={warning} className="flex gap-2">
                    <AlertTriangle className="mt-0.5 size-3.5 shrink-0 text-warn-600" aria-hidden="true" />
                    <span>{warning}</span>
                  </li>
                ))}
              </ul>
            ) : null}

            <IssueTable issues={preview.issues} truncated={preview.issues_truncated} />

            {preview.preview.length > 0 ? (
              <div className="overflow-x-auto rounded-xl border border-line">
                <table className="w-full border-collapse text-[13px]">
                  <caption className="sr-only">Normalised preview of the uploaded rows</caption>
                  <thead className="bg-canvas/60">
                    <tr className="border-b border-line">
                      <th scope="col" className="table-head">Row</th>
                      <th scope="col" className="table-head">Route</th>
                      <th scope="col" className="table-head">Airline</th>
                      <th scope="col" className="table-head">Cabin</th>
                      <th scope="col" className="table-head text-right">Fare</th>
                      <th scope="col" className="table-head">Observed</th>
                      <th scope="col" className="table-head">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {preview.preview.map((row) => (
                      <tr key={row.row_number} className="border-b border-line/70">
                        <td className="table-cell tnum">{row.source_row}</td>
                        <td className="table-cell">
                          {row.origin} → {row.destination}
                        </td>
                        <td className="table-cell">{row.airline}</td>
                        <td className="table-cell">{row.cabin_class}</td>
                        <td className="table-cell tnum text-right">
                          {row.observed_fare === null
                            ? '—'
                            : formatINRPrecise(row.observed_fare)}
                        </td>
                        <td className="table-cell">{formatRelative(row.observation_timestamp_utc)}</td>
                        <td className="table-cell">
                          <Badge tone={STATUS_TONE[row.quality_status] ?? 'neutral'}>
                            {row.quality_status}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
          </div>
        ) : null}
      </CardBody>
    </Card>
  )
}

function ObservationsCard({ reloadKey }: { reloadKey: number }) {
  const [origin, setOrigin] = useState('')
  const [destination, setDestination] = useState('')
  const [cabin, setCabin] = useState('')
  const [applied, setApplied] = useState({ origin: '', destination: '', cabin: '' })

  const observations = useAsync<FareObservations>(
    (signal) =>
      api.dataObservations(
        {
          limit: 25,
          offset: 0,
          ...(applied.origin ? { origin: applied.origin } : {}),
          ...(applied.destination ? { destination: applied.destination } : {}),
          ...(applied.cabin ? { cabin_class: applied.cabin } : {}),
        },
        { signal },
      ),
    [applied, reloadKey],
  )

  return (
    <Card>
      <CardHeader
        title="Historical fare observations"
        description="Stored observations with their provider and collection metadata."
        icon={<History className="size-4" aria-hidden="true" />}
      />
      <CardBody className="space-y-4 pt-4">
        <form
          className="grid gap-3 sm:grid-cols-[1fr_1fr_170px_auto] sm:items-end"
          onSubmit={(event) => {
            event.preventDefault()
            setApplied({ origin, destination, cabin })
          }}
        >
          <TextField
            label="Origin"
            placeholder="Delhi"
            value={origin}
            onChange={(event) => setOrigin(event.target.value)}
          />
          <TextField
            label="Destination"
            placeholder="Mumbai"
            value={destination}
            onChange={(event) => setDestination(event.target.value)}
          />
          <SelectField
            label="Cabin"
            value={cabin}
            onChange={(event) => setCabin(event.target.value)}
            options={[
              { value: '', label: 'Any cabin' },
              { value: 'Economy', label: 'Economy' },
              { value: 'Business', label: 'Business' },
            ]}
          />
          <Button type="submit" variant="secondary">
            Filter
          </Button>
        </form>

        {observations.loading ? <Skeleton className="h-32 w-full" /> : null}
        {observations.error ? (
          <Alert tone="danger" title="Observations unavailable">
            {observations.error.message}
          </Alert>
        ) : null}
        {observations.data && observations.data.items.length === 0 ? (
          <EmptyState
            title="No observations stored yet"
            description="Import a CSV or XLSX file above to add historical fare records. Nothing is generated or simulated here."
          />
        ) : null}
        {observations.data && observations.data.items.length > 0 ? (
          <div className="overflow-x-auto rounded-xl border border-line">
            <table className="w-full border-collapse text-[13px]">
              <caption className="sr-only">
                Imported fare observations, newest observation first
              </caption>
              <thead className="bg-canvas/60">
                <tr className="border-b border-line">
                  <th scope="col" className="table-head">Observed</th>
                  <th scope="col" className="table-head">Route</th>
                  <th scope="col" className="table-head">Airline</th>
                  <th scope="col" className="table-head">Cabin</th>
                  <th scope="col" className="table-head text-right">Fare</th>
                  <th scope="col" className="table-head">Provider</th>
                  <th scope="col" className="table-head">Quality</th>
                </tr>
              </thead>
              <tbody>
                {observations.data.items.map((item) => (
                  <tr key={item.observation_id} className="border-b border-line/70">
                    <td className="table-cell">{formatRelative(item.observation_timestamp_utc)}</td>
                    <td className="table-cell">
                      {item.origin} → {item.destination}
                    </td>
                    <td className="table-cell">{item.airline}</td>
                    <td className="table-cell">{item.cabin_class}</td>
                    <td className="table-cell tnum text-right">
                      {item.currency} {formatINRPrecise(item.observed_fare)}
                    </td>
                    <td className="table-cell font-mono text-[11px]">{item.source_provider}</td>
                    <td className="table-cell">
                      <Badge tone={STATUS_TONE[item.data_quality_status] ?? 'neutral'}>
                        {item.data_quality_status}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
        {observations.data && observations.data.items.length > 0 ? (
          <p className="text-[11px] leading-relaxed text-ink-400">
            {CLASSIFICATION_LABEL}. {observations.data.disclaimer}
          </p>
        ) : null}
      </CardBody>
    </Card>
  )
}

function RouteHistoryCard({ reloadKey }: { reloadKey: number }) {
  const [origin, setOrigin] = useState('Delhi')
  const [destination, setDestination] = useState('Mumbai')
  const [query, setQuery] = useState<{ origin: string; destination: string } | null>(null)

  const history = useAsync<FareHistory>(
    (signal) =>
      query
        ? api.dataFareHistory(
            { origin: query.origin, destination: query.destination },
            { signal },
          )
        : Promise.resolve(null as unknown as FareHistory),
    [query, reloadKey],
    { enabled: query !== null },
  )

  return (
    <Card>
      <CardHeader
        title="Route-wise fare history"
        description="Imported observations for one directional route, with monthly medians."
        icon={<FileSpreadsheet className="size-4" aria-hidden="true" />}
      />
      <CardBody className="space-y-4 pt-4">
        <form
          className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end"
          onSubmit={(event) => {
            event.preventDefault()
            setQuery({ origin, destination })
          }}
        >
          <TextField
            label="Origin"
            value={origin}
            onChange={(event) => setOrigin(event.target.value)}
          />
          <TextField
            label="Destination"
            value={destination}
            onChange={(event) => setDestination(event.target.value)}
          />
          <Button type="submit" variant="secondary">
            Load history
          </Button>
        </form>

        {history.loading ? <Skeleton className="h-28 w-full" /> : null}
        {history.error ? (
          <Alert tone="danger" title="History unavailable">
            {history.error.message}
          </Alert>
        ) : null}
        {history.data ? (
          history.data.points.length === 0 ? (
            <p className="rounded-xl border border-line bg-canvas/50 px-3.5 py-3 text-[13px] text-ink-600">
              No imported observations for {history.data.origin} → {history.data.destination} yet.
            </p>
          ) : (
            <div className="space-y-3">
              {history.data.summary ? (
                <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                  {[
                    { label: 'Observations', value: formatNumber(history.data.summary.observations) },
                    { label: 'Min', value: formatINRPrecise(history.data.summary.min_fare) },
                    { label: 'Median', value: formatINRPrecise(history.data.summary.median_fare) },
                    { label: 'Max', value: formatINRPrecise(history.data.summary.max_fare) },
                  ].map((item) => (
                    <div key={item.label}>
                      <dt className="text-[11px] tracking-wide text-ink-500 uppercase">
                        {item.label}
                      </dt>
                      <dd className="tnum text-[15px] font-semibold text-ink-900">{item.value}</dd>
                    </div>
                  ))}
                </dl>
              ) : (
                <Alert tone="info" title="Aggregates suppressed">
                  {history.data.note}
                </Alert>
              )}

              {history.data.monthly.length > 0 ? (
                <div className="overflow-x-auto rounded-xl border border-line">
                  <table className="w-full border-collapse text-[13px]">
                    <caption className="sr-only">Monthly fare medians</caption>
                    <thead className="bg-canvas/60">
                      <tr className="border-b border-line">
                        <th scope="col" className="table-head">Month</th>
                        <th scope="col" className="table-head text-right">Observations</th>
                        <th scope="col" className="table-head text-right">Min</th>
                        <th scope="col" className="table-head text-right">Median</th>
                        <th scope="col" className="table-head text-right">Max</th>
                      </tr>
                    </thead>
                    <tbody>
                      {history.data.monthly.map((month) => (
                        <tr key={month.period} className="border-b border-line/70">
                          <td className="table-cell tnum">{month.period}</td>
                          <td className="table-cell tnum text-right">
                            {formatNumber(month.observations)}
                          </td>
                          <td className="table-cell tnum text-right">
                            {formatINRPrecise(month.min_fare)}
                          </td>
                          <td className="table-cell tnum text-right">
                            {formatINRPrecise(month.median_fare)}
                          </td>
                          <td className="table-cell tnum text-right">
                            {formatINRPrecise(month.max_fare)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : null}
              <p className="text-[11px] text-ink-400">
                {CLASSIFICATION_LABEL}. {history.data.note}
              </p>
            </div>
          )
        ) : null}
      </CardBody>
    </Card>
  )
}

export default function DataIntelligencePage() {
  const [reloadKey, setReloadKey] = useState(0)

  const providers = useAsync<DataProvidersResponse>((signal) => api.dataProviders({ signal }), [])
  const quality = useAsync<DataQualitySummary>((signal) => api.dataQuality({ signal }), [reloadKey])
  const jobs = useAsync(
    (signal) => api.dataIngestions({ limit: 10, offset: 0 }, { signal }),
    [reloadKey],
  )

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Data intelligence"
        title="Fare observation data"
        description="Import historical fare observations with their provenance, validate them row by row, and inspect route history. Nothing on this page is a live price."
      />

      {providers.data && !providers.data.live_data_available ? (
        <Alert tone="warn" title="Live fare data is unavailable" live>
          {providers.data.message} Imports below create <strong>historical observations</strong>,
          never live quotations.
        </Alert>
      ) : null}

      {providers.loading ? <Skeleton className="h-16 w-full" /> : null}
      {providers.error ? (
        <Alert tone="danger" title="Provider status unavailable">
          {providers.error.message}
        </Alert>
      ) : null}

      {quality.data ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            label="Stored observations"
            value={formatNumber(quality.data.observations.total_observations)}
            hint="Imported historical records"
            tone="brand"
          />
          <StatCard
            label="Routes covered"
            value={formatNumber(quality.data.observations.route_count)}
            hint="Distinct directional routes"
          />
          <StatCard
            label="Ingestion jobs"
            value={formatNumber(quality.data.ingestion.jobs_total)}
            hint="Previews and imports"
          />
          <StatCard
            label="Warnings stored"
            value={formatNumber(quality.data.observations.by_status.warning ?? 0)}
            hint="Kept with a quality flag"
          />
        </div>
      ) : null}

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_360px] [&>*]:min-w-0">
        <div className="space-y-5">
          <ImportPanel onStored={() => setReloadKey((value) => value + 1)} />
          <ObservationsCard reloadKey={reloadKey} />
          <RouteHistoryCard reloadKey={reloadKey} />
        </div>

        <div className="space-y-5">
          {providers.data ? <ProvidersCard data={providers.data} /> : null}

          <Card>
            <CardHeader
              title="Ingestion history"
              description="Newest first. A preview never reports stored rows."
            />
            <CardBody className="pt-4">
              {jobs.loading ? <Skeleton className="h-24 w-full" /> : null}
              {jobs.error ? (
                <Alert tone="danger" title="History unavailable">
                  {jobs.error.message}
                </Alert>
              ) : null}
              {jobs.data && jobs.data.items.length === 0 ? (
                <p className="text-[13px] text-ink-500">No ingestion jobs yet.</p>
              ) : null}
              <ul className="space-y-2">
                {jobs.data?.items.map((job) => (
                  <li key={job.job_id} className="rounded-xl border border-line px-3.5 py-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-[13px] font-medium text-ink-900">
                        {job.filename}
                      </span>
                      <Badge tone={STATUS_TONE[job.status] ?? 'neutral'}>
                        {job.status.replaceAll('_', ' ')}
                      </Badge>
                    </div>
                    <p className="mt-1 text-[12px] text-ink-500">
                      {formatNumber(job.counts.accepted_rows)} accepted ·{' '}
                      {formatNumber(job.counts.warning_rows)} warning ·{' '}
                      {formatNumber(job.counts.rejected_rows)} rejected ·{' '}
                      {formatNumber(job.counts.duplicate_rows)} duplicate ·{' '}
                      {formatNumber(job.counts.inserted_rows)} stored
                    </p>
                    <p className="mt-1 flex items-center gap-1.5 text-[11px] text-ink-400">
                      <StatusDot tone={STATUS_DOT[job.status] ?? 'neutral'} />
                      {formatRelative(job.created_at)} · {job.provider}
                    </p>
                  </li>
                ))}
              </ul>
            </CardBody>
          </Card>

          {quality.data ? (
            <Card>
              <CardHeader
                title="Quality checks"
                description="Rejected rows are never stored; warnings are stored with a flag."
              />
              <CardBody className="pt-4">
                <ul className="space-y-1.5">
                  {quality.data.checks.map((check) => (
                    <li
                      key={check.code}
                      className="flex items-start justify-between gap-2 text-[12px]"
                    >
                      <span className="text-ink-600">{check.label}</span>
                      <span
                        className={
                          check.severity === 'rejected'
                            ? 'shrink-0 text-danger-600'
                            : 'shrink-0 text-warn-600'
                        }
                      >
                        {check.severity === 'rejected' ? (
                          <CheckCircle2 className="size-3.5" aria-label="rejected" />
                        ) : (
                          <AlertTriangle className="size-3.5" aria-label="warning" />
                        )}
                      </span>
                    </li>
                  ))}
                </ul>
              </CardBody>
            </Card>
          ) : null}
        </div>
      </div>
    </div>
  )
}
