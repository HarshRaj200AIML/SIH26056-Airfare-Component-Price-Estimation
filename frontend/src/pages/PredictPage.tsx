import { ArrowRight, CircleHelp, Info, PlaneTakeoff } from 'lucide-react'
import { useNavigate } from 'react-router-dom'

import { PredictionForm } from '../components/predict/PredictionForm'
import { Alert } from '../components/ui/Alert'
import { Card, CardHeader } from '../components/ui/Card'
import { PageGrid, PageHeader } from '../components/ui/PageHeader'
import { Skeleton } from '../components/ui/Feedback'
import { usePredictionStore } from '../context/PredictionContext'
import { useCatalogs } from '../hooks/useCatalogs'
import { formatINR } from '../lib/format'

export default function PredictPage() {
  const navigate = useNavigate()
  const catalogs = useCatalogs()
  const { setPrediction } = usePredictionStore()

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Step 1 of 3"
        title="Estimate an airfare"
        description="Enter the trip details the model was trained on. Every dropdown is read from the model's own schema, and the server re-validates the submission."
      />

      <PageGrid>
        <Card>
          <CardHeader
            title="Trip details"
            description="All fields are required unless marked optional."
            icon={<PlaneTakeoff className="size-4.5" aria-hidden="true" />}
          />
          <div className="card-pad pt-5">
            {catalogs.loading ? (
              <div className="space-y-4" aria-busy="true" aria-live="polite">
                <div className="grid gap-4 sm:grid-cols-2">
                  <Skeleton className="h-[68px]" />
                  <Skeleton className="h-[68px]" />
                </div>
                <Skeleton className="h-[112px]" />
                <div className="grid gap-4 sm:grid-cols-2">
                  <Skeleton className="h-[68px]" />
                  <Skeleton className="h-[68px]" />
                </div>
                <span className="sr-only">Loading the supported airlines, cities and cabins…</span>
              </div>
            ) : (
              <PredictionForm
                catalogs={catalogs.data}
                catalogsError={catalogs.error}
                onSuccess={(request, result) => {
                  setPrediction(request, result)
                  navigate('/results')
                }}
              />
            )}
          </div>
        </Card>

        <aside className="space-y-4">
          <Card className="card-pad">
            <h2 className="text-sm font-semibold text-ink-900">What the model uses</h2>
            <ul className="mt-3 space-y-2 text-[13px] leading-relaxed text-ink-500">
              <li className="flex gap-2">
                <ArrowRight className="mt-0.5 size-3.5 shrink-0 text-brand-600" aria-hidden="true" />
                Airline, cabin, origin, destination and stop count.
              </li>
              <li className="flex gap-2">
                <ArrowRight className="mt-0.5 size-3.5 shrink-0 text-brand-600" aria-hidden="true" />
                Scheduled duration and days between booking and departure.
              </li>
              <li className="flex gap-2">
                <ArrowRight className="mt-0.5 size-3.5 shrink-0 text-brand-600" aria-hidden="true" />
                Derived features (non-stop flag, low-cost flag, red-eye and slot ordinals) computed by
                the backend, never by this page.
              </li>
            </ul>
          </Card>

          {catalogs.data.cabins.length > 0 ? (
            <Card className="card-pad">
              <h2 className="text-sm font-semibold text-ink-900">Interval widths</h2>
              <p className="mt-1 text-xs text-ink-500">
                Conformal half-widths reported by the API — intervals are calibrated per cabin.
              </p>
              <ul className="mt-3 space-y-2">
                {catalogs.data.cabins.map((cabin) => (
                  <li key={cabin.cabin} className="flex items-baseline justify-between gap-3 text-[13px]">
                    <span className="text-ink-700">{cabin.cabin}</span>
                    <span className="tnum font-medium text-ink-900">
                      ±{formatINR(cabin.interval_half_width_inr)}
                    </span>
                  </li>
                ))}
              </ul>
            </Card>
          ) : null}

          <Alert tone="info" title="No travel-date inputs">
            The training corpus has no departure date or booking timestamp, so this model cannot
            estimate weekday, seasonal or holiday effects. Adding a date field would misrepresent what
            the model knows.
          </Alert>

          <Card className="card-pad">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-ink-900">
              <CircleHelp className="size-4 text-brand-600" aria-hidden="true" />
              Supported values
            </h2>
            <dl className="mt-3 space-y-2 text-[13px]">
              <div className="flex justify-between gap-3">
                <dt className="text-ink-500">Airlines</dt>
                <dd className="font-medium text-ink-900">{catalogs.data.airlines.length || '—'}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-ink-500">Cities</dt>
                <dd className="font-medium text-ink-900">{catalogs.data.cities.length || '—'}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-ink-500">Directional routes</dt>
                <dd className="font-medium text-ink-900">{catalogs.data.routes.length || '—'}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-ink-500">Cabins</dt>
                <dd className="font-medium text-ink-900">
                  {catalogs.data.cabins.map((cabin) => cabin.cabin).join(', ') || '—'}
                </dd>
              </div>
            </dl>
            {catalogs.data.stopsNote ? (
              <p className="mt-3 flex gap-2 text-[11px] leading-relaxed text-ink-400">
                <Info className="mt-0.5 size-3 shrink-0" aria-hidden="true" />
                {catalogs.data.stopsNote}
              </p>
            ) : null}
          </Card>
        </aside>
      </PageGrid>
    </div>
  )
}
