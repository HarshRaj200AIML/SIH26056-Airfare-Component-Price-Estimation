import { ArrowRightLeft, Info, Route, TriangleAlert } from 'lucide-react'
import { useState } from 'react'

import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { Card, CardHeader } from '../components/ui/Card'
import { SelectField, TextField } from '../components/ui/Field'
import { EmptyState, Skeleton } from '../components/ui/Feedback'
import { PageGrid, PageHeader } from '../components/ui/PageHeader'
import { useCatalogs } from '../hooks/useCatalogs'
import { ApiError } from '../lib/api/client'
import { api } from '../lib/api/endpoints'
import type { RouteCandidate, RouteOptimizeResponse } from '../lib/api/types'
import { formatINR, formatINRPrecise, formatPercent, stopLabel } from '../lib/format'

const BUDGET_STATUS_COPY: Record<string, string> = {
  within: 'within budget',
  over: 'over budget',
  unknown: 'budget not scored',
}

function CandidateCard({
  candidate,
  recommended,
}: {
  candidate: RouteCandidate
  recommended: boolean
}) {
  return (
    <Card className={recommended ? 'card-pad ring-1 ring-brand-600/30' : 'card-pad'}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold tracking-wider text-brand-600 uppercase">
            #{candidate.rank} · {candidate.kind === 'direct' ? 'Direct route' : 'Two-leg estimate'}
          </p>
          <h3 className="mt-1 text-base font-semibold text-ink-900">
            {candidate.airline}
            {candidate.via_city ? ` via ${candidate.via_city}` : ''}
          </h3>
          <p className="mt-0.5 font-mono text-[11px] text-ink-500">
            {candidate.legs.join(' + ')} · {candidate.stops === 0 ? 'non-stop' : `${candidate.stops} stop`}
          </p>
        </div>
        <div className="text-right">
          <p className="tnum text-lg font-semibold text-ink-900">
            {formatINR(candidate.estimated_fare)}
          </p>
          <p className="tnum text-[11px] text-ink-500">
            {formatINR(candidate.lower_bound)} – {formatINR(candidate.upper_bound)}
          </p>
        </div>
      </div>

      <dl className="mt-3 grid grid-cols-2 gap-3 border-t border-line pt-3 text-[12px] sm:grid-cols-3">
        <div>
          <dt className="text-ink-500">Budget</dt>
          <dd className="font-medium text-ink-900">
            {BUDGET_STATUS_COPY[candidate.budget_status]}
            {candidate.headroom_inr !== null ? (
              <span className="ml-1 text-ink-500">
                ({candidate.headroom_inr >= 0 ? '+' : '−'}
                {formatINR(Math.abs(candidate.headroom_inr))})
              </span>
            ) : null}
          </dd>
        </div>
        <div>
          <dt className="text-ink-500">Uncertainty</dt>
          <dd className="tnums text-ink-900">{formatPercent(candidate.relative_half_width_pct)}</dd>
        </div>
        <div>
          <dt className="text-ink-500">Duration</dt>
          <dd className="text-ink-900">
            {candidate.duration_hours === null ? '—' : `${candidate.duration_hours.toFixed(2)} h`}
            {candidate.duration_excludes_layover ? (
              <span className="ml-1 text-[11px] text-ink-400">excl. layover</span>
            ) : null}
          </dd>
        </div>
      </dl>

      <ul className="mt-3 space-y-1 text-[12px] leading-relaxed text-ink-500">
        {candidate.explanation.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>

      {candidate.warnings.length ? (
        <div className="mt-3 rounded-lg border border-warn-600/20 bg-warn-50 px-3 py-2">
          <p className="text-[11px] font-semibold tracking-wide text-ink-600 uppercase">
            Not a bookable itinerary
          </p>
          <ul className="mt-1 space-y-1 text-[11px] leading-relaxed text-ink-600">
            {candidate.warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </div>
      ) : null}

      <details className="mt-3 text-[11px] text-ink-500">
        <summary className="cursor-pointer font-medium text-ink-600">
          Ranking score {candidate.score.toFixed(2)}
        </summary>
        <ul className="mt-2 space-y-1">
          {candidate.ranking_components.map((component) => (
            <li key={component.name} className="flex justify-between gap-3 font-mono">
              <span>
                {component.name}: {component.value.toFixed(2)}
              </span>
              <span className="text-right text-ink-400">{component.note}</span>
            </li>
          ))}
        </ul>
      </details>
    </Card>
  )
}

export default function RouteOptimizerPage() {
  const catalogs = useCatalogs()
  const [origin, setOrigin] = useState('')
  const [destination, setDestination] = useState('')
  const [cabin, setCabin] = useState('Economy')
  const [budget, setBudget] = useState('')
  const [maxDuration, setMaxDuration] = useState('')
  const [daysLeft, setDaysLeft] = useState('15')
  const [airline, setAirline] = useState('')
  const [result, setResult] = useState<RouteOptimizeResponse | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [busy, setBusy] = useState(false)

  const bestCandidate = result?.candidates[0] ?? null
  const cityOptions = catalogs.data.cities.map((value) => ({ value, label: value }))
  const cabinOptions = catalogs.data.cabins.map((item) => ({ value: item.cabin, label: item.cabin }))
  const airlineOptions = [
    { value: '', label: 'Any carrier (all trained carriers)' },
    ...catalogs.data.airlines.map((value) => ({ value, label: value })),
  ]

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    setError(null)
    if (!origin || !destination) {
      setError(new ApiError({ message: 'Choose an origin and a destination.', code: 'MISSING_INPUT', status: 0 }))
      return
    }
    setBusy(true)
    try {
      const payload = {
        source_city: origin,
        destination_city: destination,
        cabin,
        days_left: Number(daysLeft),
        ...(budget.trim() ? { budget: Number(budget) } : {}),
        ...(maxDuration.trim() ? { max_duration_hours: Number(maxDuration) } : {}),
        ...(airline ? { airlines: [airline] } : {}),
      }
      setResult(await api.optimizeRoute(payload))
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : null)
      setResult(null)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Phase 12 · Route intelligence"
        title="Route and budget optimizer"
        description="Compares supported directional routes for one itinerary and ranks them against your budget with a published scoring rule. Connecting options are two independent model estimates, never a bookable connection."
      />

      <PageGrid>
        <Card>
          <CardHeader
            title="Trip and constraints"
            description="Durations come from the corpus median for the route unless you supply one."
            icon={<Route className="size-4.5" aria-hidden="true" />}
          />
          <div className="card-pad pt-5">
            {catalogs.loading ? (
              <div className="space-y-4" aria-busy="true">
                <Skeleton className="h-[68px]" />
                <Skeleton className="h-[140px]" />
              </div>
            ) : (
              <form onSubmit={submit} className="space-y-5">
                {error ? (
                  <Alert tone="danger" title="The optimizer could not answer" live>
                    {error.message}
                  </Alert>
                ) : null}

                <div className="grid gap-4 sm:grid-cols-2">
                  <SelectField
                    label="Origin city"
                    required
                    placeholder="Select origin"
                    options={cityOptions}
                    value={origin}
                    onChange={(event) => setOrigin(event.target.value)}
                  />
                  <SelectField
                    label="Destination city"
                    required
                    placeholder="Select destination"
                    options={cityOptions}
                    value={destination}
                    onChange={(event) => setDestination(event.target.value)}
                  />
                  <SelectField
                    label="Cabin class"
                    options={cabinOptions}
                    value={cabin}
                    onChange={(event) => setCabin(event.target.value)}
                  />
                  <SelectField
                    label="Airline preference"
                    options={airlineOptions}
                    value={airline}
                    onChange={(event) => setAirline(event.target.value)}
                    hint="A preferred carrier gets a ranking bonus, not a hidden discount."
                  />
                  <TextField
                    label="Budget (INR)"
                    type="number"
                    inputMode="decimal"
                    min={0}
                    step="1"
                    placeholder="5000"
                    value={budget}
                    onChange={(event) => setBudget(event.target.value)}
                    hint="Optional. Without it no candidate is called feasible."
                  />
                  <TextField
                    label="Max duration (hours)"
                    type="number"
                    inputMode="decimal"
                    min={0}
                    step="0.1"
                    placeholder="4"
                    value={maxDuration}
                    onChange={(event) => setMaxDuration(event.target.value)}
                    hint="Optional. Candidates above it are ranked last, never hidden."
                  />
                  <TextField
                    label="Days before departure"
                    type="number"
                    inputMode="numeric"
                    min={1}
                    max={49}
                    step="1"
                    value={daysLeft}
                    onChange={(event) => setDaysLeft(event.target.value)}
                    hint="The model supports 1–49 days."
                  />
                </div>

                <div className="flex flex-col-reverse gap-2 border-t border-line pt-5 sm:flex-row sm:items-center sm:justify-end">
                  <Button type="submit" loading={busy} icon={<ArrowRightLeft className="size-4" aria-hidden="true" />}>
                    {busy ? 'Comparing…' : 'Compare routes'}
                  </Button>
                </div>
              </form>
            )}
          </div>
        </Card>

        <aside className="space-y-4">
          {result?.supported === false ? (
            <Alert tone="warn" title="No estimate for this pair" live>
              {result.unsupported_reason}
            </Alert>
          ) : null}

          {result?.supported ? (
            <Card className="card-pad" role="status">
              <h2 className="text-sm font-semibold text-ink-900">Recommendation</h2>
              <p className="mt-2 text-[13px] leading-relaxed text-ink-700">{result.recommendation}</p>
              <p className="mt-2 font-mono text-[11px] text-ink-500">
                {result.feasibility} · {result.candidates.length} candidates ·{' '}
                {result.persisted ? 'plan stored' : 'not stored'}
              </p>
            </Card>
          ) : null}

          {!result ? (
            <EmptyState
              title="No comparison yet"
              description="Choose a route and run the comparison. Every row is a model estimate with its own interval."
              icon={<Route className="size-5" aria-hidden="true" />}
            />
          ) : null}

          <Alert tone="info" title="What this is not">
            A connecting candidate is the sum of two model estimates. There is no schedule, layover,
            carrier agreement or through-ticket fare in this dataset, and no option here is bookable.
          </Alert>
        </aside>
      </PageGrid>

      {result?.supported && result.candidates.length ? (
        <section aria-label="Ranked candidates" className="space-y-4">
          <div className="flex items-center gap-2">
            <h2 className="text-sm font-semibold text-ink-900">Ranked candidates</h2>
            <span className="font-mono text-[11px] text-ink-500">
              {cabin} · {result.days_left} d before departure
            </span>
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            {result.candidates.map((candidate) => (
              <CandidateCard
                key={candidate.candidate_id}
                candidate={candidate}
                recommended={candidate.candidate_id === result.recommended_candidate_id}
              />
            ))}
          </div>
          <Card className="card-pad">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-ink-900">
              <TriangleAlert className="size-4 text-warn-600" aria-hidden="true" />
              How the ranking works
            </h3>
            <p className="mt-2 text-[12px] leading-relaxed text-ink-500">{result.ranking_method}</p>
            <ul className="mt-3 space-y-2 text-[12px] leading-relaxed text-ink-500">
              {result.limitations.map((item) => (
                <li key={item} className="flex gap-2">
                  <Info className="mt-0.5 size-3 shrink-0 text-ink-400" aria-hidden="true" />
                  {item}
                </li>
              ))}
            </ul>
            {bestCandidate ? (
              <p className="mt-3 font-mono text-[11px] text-ink-400">
                best {formatINRPrecise(bestCandidate.estimated_fare)} · {bestCandidate.airline}
                {bestCandidate.via_city ? ` via ${bestCandidate.via_city}` : ' direct'} ·{' '}
                {stopLabel(bestCandidate.stops)}
              </p>
            ) : null}
          </Card>
        </section>
      ) : null}
    </div>
  )
}
