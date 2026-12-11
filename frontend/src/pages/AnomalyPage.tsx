import { Activity, Filter, ShieldQuestion } from 'lucide-react'
import { useEffect, useState } from 'react'

import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { Card, CardHeader } from '../components/ui/Card'
import { SelectField, TextField } from '../components/ui/Field'
import { Skeleton } from '../components/ui/Feedback'
import { PageGrid, PageHeader } from '../components/ui/PageHeader'
import { useCatalogs } from '../hooks/useCatalogs'
import { ApiError } from '../lib/api/client'
import { api } from '../lib/api/endpoints'
import type { AnomalyDetection, AnomalyHistory, AnomalySummary } from '../lib/api/types'
import { formatINR, formatINRPrecise, formatNumber, formatPercent, formatRelative, stopLabel } from '../lib/format'

const CLASS_TONE: Record<string, string> = {
  normal: 'bg-success-50 text-success-700 border-success-600/20',
  unusual: 'bg-warn-50 text-warn-700 border-warn-600/20',
  highly_unusual: 'bg-danger-50 text-danger-700 border-danger-600/20',
}

function ResultCard({ result }: { result: AnomalyDetection }) {
  const insufficient = result.status === 'insufficient_evidence'
  return (
    <Card className="card-pad" role="status">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
            {insufficient ? 'Insufficient evidence' : 'Detection result'}
          </p>
          <h2 className="mt-1 text-base font-semibold text-ink-900">
            {insufficient ? 'Not enough data to judge' : (result.classification ?? '').replace('_', ' ')}
            {!insufficient && result.direction !== 'none' ? ` · ${result.direction}` : ''}
          </h2>
        </div>
        {!insufficient && result.classification ? (
          <span className={`rounded-full border px-2.5 py-1 text-[11px] font-medium ${CLASS_TONE[result.classification]}`}>
            severity {result.severity}
          </span>
        ) : null}
      </div>

      <p className="mt-3 text-[13px] leading-relaxed text-ink-700">{result.reason}</p>

      <dl className="mt-4 grid grid-cols-2 gap-3 text-[13px] sm:grid-cols-3">
        <div>
          <dt className="text-ink-500">Your fare</dt>
          <dd className="tnum font-medium text-ink-900">{formatINRPrecise(result.observed_fare)}</dd>
        </div>
        <div>
          <dt className="text-ink-500">Reference median</dt>
          <dd className="tnum font-medium text-ink-900">{formatINRPrecise(result.expected_fare)}</dd>
        </div>
        <div>
          <dt className="text-ink-500">Model estimate</dt>
          <dd className="tnum font-medium text-ink-900">{formatINRPrecise(result.model_estimate)}</dd>
        </div>
        <div>
          <dt className="text-ink-500">Modified z-score</dt>
          <dd className="tnum font-medium text-ink-900">
            {result.score === null ? '—' : result.score.toFixed(3)}
          </dd>
        </div>
        <div>
          <dt className="text-ink-500">vs median</dt>
          <dd className="tnum font-medium text-ink-900">{formatPercent(result.residual_pct)}</dd>
        </div>
        <div>
          <dt className="text-ink-500">Sample</dt>
          <dd className="tnum font-medium text-ink-900">
            {result.baseline ? formatNumber(result.baseline.sample_size) : '—'}
          </dd>
        </div>
      </dl>

      {result.baseline ? (
        <div className="mt-4 rounded-xl border border-line bg-canvas/60 px-3.5 py-3">
          <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
            Reference group
          </p>
          <p className="mt-1 font-mono text-[12px] text-ink-700">{result.baseline.reference_group}</p>
          <p className="mt-1 text-[12px] leading-relaxed text-ink-500">
            median {formatINR(result.baseline.median_inr)} · MAD {formatINR(result.baseline.mad_inr)} ·
            p10 {formatINR(result.baseline.p10_inr)} · p90 {formatINR(result.baseline.p90_inr)} ·{' '}
            minimum sample {result.baseline.minimum_sample}
          </p>
        </div>
      ) : null}

      <p className="mt-3 font-mono text-[11px] text-ink-400">
        {result.method} · {result.persisted ? 'stored' : 'not stored'}
        {result.persistence_note ? ` · ${result.persistence_note}` : ''}
      </p>
    </Card>
  )
}

export default function AnomalyPage() {
  const catalogs = useCatalogs()
  const [airline, setAirline] = useState('')
  const [source, setSource] = useState('')
  const [destination, setDestination] = useState('')
  const [cabin, setCabin] = useState('Economy')
  const [stops, setStops] = useState('zero')
  const [duration, setDuration] = useState('2.17')
  const [daysLeft, setDaysLeft] = useState('15')
  const [fare, setFare] = useState('')
  const [result, setResult] = useState<AnomalyDetection | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [busy, setBusy] = useState(false)
  const [history, setHistory] = useState<AnomalyHistory | null>(null)
  const [summary, setSummary] = useState<AnomalySummary | null>(null)
  const [historyError, setHistoryError] = useState<string | null>(null)
  const [cabinFilter, setCabinFilter] = useState('')

  async function loadHistory(cabinValue = '') {
    try {
      const [rows, aggregate] = await Promise.all([
        api.anomalyHistory({ limit: 10, cabin: cabinValue || undefined }),
        api.anomalySummary(),
      ])
      setHistory(rows)
      setSummary(aggregate)
      setHistoryError(null)
    } catch (caught) {
      setHistoryError(caught instanceof ApiError ? caught.message : 'History could not be loaded.')
    }
  }

  useEffect(() => {
    void loadHistory()
  }, [])

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    setError(null)
    if (!airline || !source || !destination || !fare) {
      setError(new ApiError({ message: 'Fill the itinerary and the fare you want to score.', code: 'MISSING_INPUT', status: 0 }))
      return
    }
    setBusy(true)
    try {
      const detection = await api.detectAnomaly({
        airline,
        source_city: source,
        destination_city: destination,
        cabin,
        stops,
        duration: Number(duration),
        days_left: Number(daysLeft),
        observed_fare: Number(fare),
      })
      setResult(detection)
      if (detection.persisted) void loadHistory(cabinFilter)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : null)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Phase 13 · Anomaly intelligence"
        title="Fare anomaly detection"
        description="Compares a fare with a robust, context-matched reference group (route · carrier · cabin) using a modified z-score. Statistical, not accusatory: an anomaly is never called fraud."
      />

      <PageGrid>
        <Card>
          <CardHeader
            title="Score a fare"
            description="The fare is a number you supply; the service cannot verify it against any feed."
            icon={<Activity className="size-4.5" aria-hidden="true" />}
          />
          <div className="card-pad pt-5">
            {catalogs.loading ? (
              <Skeleton className="h-[220px]" />
            ) : (
              <form onSubmit={submit} className="space-y-5">
                {error ? (
                  <Alert tone="danger" title="Detection failed" live>
                    {error.message}
                  </Alert>
                ) : null}
                <div className="grid gap-4 sm:grid-cols-2">
                  <SelectField
                    label="Airline"
                    required
                    placeholder="Select airline"
                    options={catalogs.data.airlines.map((value) => ({ value, label: value }))}
                    value={airline}
                    onChange={(event) => setAirline(event.target.value)}
                  />
                  <SelectField
                    label="Cabin class"
                    options={catalogs.data.cabins.map((item) => ({ value: item.cabin, label: item.cabin }))}
                    value={cabin}
                    onChange={(event) => setCabin(event.target.value)}
                  />
                  <SelectField
                    label="Origin"
                    required
                    placeholder="Select origin"
                    options={catalogs.data.cities.map((value) => ({ value, label: value }))}
                    value={source}
                    onChange={(event) => setSource(event.target.value)}
                  />
                  <SelectField
                    label="Destination"
                    required
                    placeholder="Select destination"
                    options={catalogs.data.cities.map((value) => ({ value, label: value }))}
                    value={destination}
                    onChange={(event) => setDestination(event.target.value)}
                  />
                  <SelectField
                    label="Stops"
                    options={catalogs.data.stops.map((value) => ({ value, label: stopLabel(value) }))}
                    value={stops}
                    onChange={(event) => setStops(event.target.value)}
                  />
                  <TextField
                    label="Duration (hours)"
                    type="number"
                    step="0.01"
                    value={duration}
                    onChange={(event) => setDuration(event.target.value)}
                  />
                  <TextField
                    label="Days before departure"
                    type="number"
                    min={1}
                    max={49}
                    value={daysLeft}
                    onChange={(event) => setDaysLeft(event.target.value)}
                  />
                  <TextField
                    label="Fare to score (INR)"
                    required
                    type="number"
                    min={1}
                    step="1"
                    placeholder="9500"
                    value={fare}
                    onChange={(event) => setFare(event.target.value)}
                  />
                </div>
                <div className="flex justify-end border-t border-line pt-5">
                  <Button type="submit" loading={busy}>
                    {busy ? 'Scoring…' : 'Detect anomaly'}
                  </Button>
                </div>
              </form>
            )}
          </div>
        </Card>

        <aside className="space-y-4">
          {result ? (
            <ResultCard result={result} />
          ) : (
            <Card className="card-pad">
              <h2 className="flex items-center gap-2 text-sm font-semibold text-ink-900">
                <ShieldQuestion className="size-4 text-brand-600" aria-hidden="true" />
                How a fare is judged
              </h2>
              <ol className="mt-3 space-y-2 text-[13px] leading-relaxed text-ink-500">
                <li>1. The reference group is route · carrier · cabin, widened only if too small.</li>
                <li>2. The fare is scored with 0.6745 · (x − median) / MAD.</li>
                <li>3. Below 3.5 is normal; 3.5–5 unusual; above 5 highly unusual.</li>
                <li>4. Too few comparable rows means insufficient evidence, never a guess.</li>
              </ol>
            </Card>
          )}
          <Alert tone="info" title="Not fraud detection">
            An unusual fare says the number is far from its group's median. It does not assert
            manipulation, pricing error or misconduct, and it is not a probability.
          </Alert>
        </aside>
      </PageGrid>

      <Card>
        <CardHeader
          title="Stored detections"
          description="Every scored fare is persisted with its method, reference group and sample size."
          icon={<Filter className="size-4.5" aria-hidden="true" />}
          actions={
            <SelectField
              label="Cabin filter"
              options={[
                { value: '', label: 'All cabins' },
                ...catalogs.data.cabins.map((item) => ({ value: item.cabin, label: item.cabin })),
              ]}
              value={cabinFilter}
              onChange={(event) => {
                setCabinFilter(event.target.value)
                void loadHistory(event.target.value)
              }}
            />
          }
        />
        <div className="card-pad pt-4">
          {summary ? (
            <p className="mb-3 text-[12px] text-ink-500">
              {formatNumber(summary.total_events)} stored detections ·{' '}
              {Object.entries(summary.by_classification)
                .map(([key, value]) => `${key}: ${value}`)
                .join(' · ') || 'none yet'}
            </p>
          ) : null}
          {historyError ? (
            <Alert tone="warn" title="History unavailable">
              {historyError}
            </Alert>
          ) : !history ? (
            <Skeleton className="h-24" />
          ) : history.items.length === 0 ? (
            <p className="text-[13px] text-ink-500">No detections stored yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[720px] text-left text-[12px]">
                <thead className="text-ink-500">
                  <tr className="border-b border-line">
                    <th className="py-2 pr-3 font-medium">Route</th>
                    <th className="py-2 pr-3 font-medium">Carrier</th>
                    <th className="py-2 pr-3 font-medium">Cabin</th>
                    <th className="py-2 pr-3 font-medium">Fare</th>
                    <th className="py-2 pr-3 font-medium">Median</th>
                    <th className="py-2 pr-3 font-medium">Score</th>
                    <th className="py-2 pr-3 font-medium">Class</th>
                    <th className="py-2 font-medium">When</th>
                  </tr>
                </thead>
                <tbody>
                  {history.items.map((row) => (
                    <tr key={row.id} className="border-b border-line/60">
                      <td className="py-2 pr-3 text-ink-900">
                        {row.source_city} → {row.destination_city}
                      </td>
                      <td className="py-2 pr-3 text-ink-700">{row.airline}</td>
                      <td className="py-2 pr-3 text-ink-700">{row.cabin}</td>
                      <td className="tnum py-2 pr-3 text-ink-900">{formatINR(row.observed_fare)}</td>
                      <td className="tnum py-2 pr-3 text-ink-700">{formatINR(row.expected_fare)}</td>
                      <td className="tnum py-2 pr-3 text-ink-700">{row.score.toFixed(2)}</td>
                      <td className="py-2 pr-3">
                        <span className={`rounded-full border px-2 py-0.5 text-[11px] ${CLASS_TONE[row.classification] ?? ''}`}>
                          {row.classification.replace('_', ' ')}
                        </span>
                      </td>
                      <td className="py-2 text-ink-500">{formatRelative(row.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </Card>
    </div>
  )
}
