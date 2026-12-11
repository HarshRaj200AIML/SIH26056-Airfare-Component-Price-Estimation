import { ArrowLeft, BrainCircuit, CalendarClock, Info, ListChecks, PlaneTakeoff, TriangleAlert } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'

import { FareSummary } from '../components/results/FareSummary'
import { HistoricalContextPanel } from '../components/results/HistoricalContextPanel'
import { ReliabilityPanel } from '../components/results/ReliabilityPanel'
import { Alert } from '../components/ui/Alert'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card, CardHeader } from '../components/ui/Card'
import { EmptyState } from '../components/ui/Feedback'
import { PageGrid, PageHeader } from '../components/ui/PageHeader'
import { usePredictionStore } from '../context/PredictionContext'
import { formatDateTime, formatHours, stopLabel, titleCaseSlot } from '../lib/format'

export default function ResultsPage() {
  const { result, request } = usePredictionStore()
  const navigate = useNavigate()

  // The last response is rehydrated from sessionStorage, so a stale or hand-edited entry must not be
  // able to crash the page: treat a result without a prediction as "nothing stored".
  if (!result || !request || !result.prediction) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="Step 2 of 3" title="Prediction results" />
        <EmptyState
          title="No estimate in this session"
          description="Results are held for the current browser session only. Generate an estimate to see the fare, its conformal interval and the model version that produced it."
          icon={<PlaneTakeoff className="size-5" aria-hidden="true" />}
          action={
            <Link to="/predict" className="btn-primary mt-1">
              Estimate a fare
            </Link>
          }
        />
      </div>
    )
  }

  const inputs = result.resolved_inputs

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Step 2 of 3"
        title="Prediction results"
        description="A model estimate with a calibrated error band, produced by the served Random Forest and stored in the prediction history."
        actions={
          <>
            <Button
              variant="secondary"
              onClick={() => navigate('/predict')}
              icon={<ArrowLeft className="size-4" aria-hidden="true" />}
            >
              New estimate
            </Button>
            <Button
              onClick={() => navigate('/explain')}
              icon={<BrainCircuit className="size-4" aria-hidden="true" />}
            >
              Explain this estimate
            </Button>
          </>
        }
      />

      <PageGrid>
        <div className="space-y-5">
          <FareSummary result={result} />

          {/* Phase 25: additive. Absent evidence renders nothing rather than a placeholder. */}
          {result.reliability ? <ReliabilityPanel assessment={result.reliability} /> : null}

          {/* Phase 26: additive recorded context. Renders nothing when the evidence is unavailable. */}
          <HistoricalContextPanel
            source={inputs.source_city}
            destination={inputs.destination_city}
            daysLeft={inputs.days_left}
            cabin={inputs.cabin}
            estimatedFare={result.prediction.estimated_fare}
          />

          <Card>
            <CardHeader
              title="Inputs the model received"
              description="Resolved values after the API applied its own defaults."
              icon={<ListChecks className="size-4.5" aria-hidden="true" />}
            />
            <div className="card-pad pt-5">
              <dl className="grid grid-cols-2 gap-x-4 gap-y-5 sm:grid-cols-3">
                <Detail label="Airline" value={inputs.airline ?? '—'} />
                <Detail label="Cabin" value={inputs.cabin ?? '—'} />
                <Detail label="Stops" value={stopLabel(inputs.stops)} />
                <Detail label="Origin" value={inputs.source_city ?? '—'} />
                <Detail label="Destination" value={inputs.destination_city ?? '—'} />
                <Detail label="Duration" value={formatHours(inputs.duration)} />
                <Detail label="Days left" value={inputs.days_left !== undefined ? `${inputs.days_left}` : '—'} />
                <Detail label="Departure slot" value={titleCaseSlot(inputs.departure_slot)} />
                <Detail label="Arrival slot" value={titleCaseSlot(inputs.arrival_slot)} />
              </dl>
            </div>
          </Card>
        </div>

        <aside className="space-y-4">
          <Card className="card-pad">
            <h2 className="text-sm font-semibold text-ink-900">Response details</h2>
            <dl className="mt-3 space-y-3 text-[13px]">
              <div>
                <dt className="text-ink-500">Model</dt>
                <dd className="font-medium text-ink-900">
                  {result.model.name} · {result.model.version}
                </dd>
              </div>
              <div>
                <dt className="text-ink-500">Algorithm key</dt>
                <dd className="font-mono text-xs text-ink-700">{result.model.algorithm ?? '—'}</dd>
              </div>
              <div>
                <dt className="text-ink-500">Request ID</dt>
                <dd className="font-mono text-xs break-all text-ink-700">{result.request_id}</dd>
              </div>
              <div>
                <dt className="text-ink-500">Created</dt>
                <dd className="text-ink-900">{formatDateTime(result.created_at)}</dd>
              </div>
              <div>
                <dt className="text-ink-500">Stored in history</dt>
                <dd>
                  {result.persisted ? (
                    <Badge tone="success">Yes</Badge>
                  ) : (
                    <Badge tone="warn">Not stored</Badge>
                  )}
                </dd>
              </div>
            </dl>
            {!result.persisted ? (
              <p className="mt-3 text-xs leading-relaxed text-ink-500">
                The API returned this estimate but could not write it to prediction history. The
                estimate itself is unaffected.
              </p>
            ) : null}
          </Card>

          {result.warnings.length > 0 ? (
            <Card className="card-pad">
              <h2 className="flex items-center gap-2 text-sm font-semibold text-ink-900">
                <TriangleAlert className="size-4 text-warn-600" aria-hidden="true" />
                Applied defaults
              </h2>
              <ul className="mt-2 space-y-1.5">
                {result.warnings.map((warning) => (
                  <li key={warning} className="font-mono text-[11px] leading-relaxed text-ink-500">
                    {warning}
                  </li>
                ))}
              </ul>
              <p className="mt-2 text-xs text-ink-500">
                Timing was not chosen explicitly, so the API used these values. Set the slots on the
                form to change them.
              </p>
            </Card>
          ) : null}

          <Card className="card-pad">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-ink-900">
              <CalendarClock className="size-4 text-brand-600" aria-hidden="true" />
              What is not modelled
            </h2>
            <p className="mt-2 text-[13px] leading-relaxed text-ink-500">
              No departure date exists in the training data, so weekday, month, season and holiday
              effects are absent. Treat this as a baseline estimate from historical patterns.
            </p>
          </Card>

          <Alert tone="info" title="Model estimate, not a ticket price">
            The interval expresses model error on the training corpus. It is not a fare an airline will
            honour.
          </Alert>

          <p className="flex gap-2 px-1 text-[11px] leading-relaxed text-ink-400">
            <Info className="mt-0.5 size-3 shrink-0" aria-hidden="true" />
            Continue to the explanation to see which inputs pushed this estimate up or down.
          </p>
        </aside>
      </PageGrid>
    </div>
  )
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">{label}</dt>
      <dd className="mt-1 truncate text-sm font-medium text-ink-900" title={value}>
        {value}
      </dd>
    </div>
  )
}
