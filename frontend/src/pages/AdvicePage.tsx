import { zodResolver } from '@hookform/resolvers/zod'
import {
  CheckCircle2,
  Clock,
  HelpCircle,
  Info,
  Lightbulb,
  RotateCcw,
  Scale,
  TriangleAlert,
} from 'lucide-react'
import { useMemo, useState } from 'react'
import { useForm, type SubmitHandler } from 'react-hook-form'

import {
  DAYS_LEFT_MAX,
  DAYS_LEFT_MIN,
  DURATION_MAX,
  DURATION_MIN,
  createPredictionSchema,
  emptyPredictionValues,
  type PredictionFormValues,
} from '../components/predict/schema'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { Card, CardHeader } from '../components/ui/Card'
import { SelectField, TextField } from '../components/ui/Field'
import { Skeleton } from '../components/ui/Feedback'
import { PageGrid, PageHeader } from '../components/ui/PageHeader'
import { useCatalogs } from '../hooks/useCatalogs'
import { ApiError } from '../lib/api/client'
import { api } from '../lib/api/endpoints'
import type {
  AdviceRequestInput,
  AdviceResponse,
  RiskPreference,
} from '../lib/api/types'
import { formatDateTime, formatINRPrecise, formatPercent, stopLabel } from '../lib/format'

const DECISION_META = {
  book: {
    label: 'Book now',
    tone: 'success' as const,
    icon: CheckCircle2,
    caption: 'This quote is cheaper than the model expects for this itinerary.',
  },
  wait: {
    label: 'Wait',
    tone: 'warn' as const,
    icon: Clock,
    caption: 'This quote is poor value against the model estimate — not a forecast of a price drop.',
  },
  insufficient_evidence: {
    label: 'Not enough evidence',
    tone: 'info' as const,
    icon: HelpCircle,
    caption: 'The available evidence cannot support booking or waiting either way.',
  },
} as const

const RISK_OPTIONS = [
  { value: 'low', label: 'Low — I need a big deviation before acting' },
  { value: 'medium', label: 'Medium — balanced (default)' },
  { value: 'high', label: 'High — a small deviation is enough for me' },
]

const CONFIDENCE_COPY: Record<string, string> = {
  high: 'high confidence',
  medium: 'medium confidence',
  low: 'low confidence',
  unknown: 'confidence unknown',
}

/** Quotes and budgets are money, so they are validated here rather than coerced silently. */
function parseAmount(raw: string, field: string): { value?: number; error?: string } {
  if (!raw.trim()) return {}
  const value = Number(raw)
  if (!Number.isFinite(value) || value <= 0) {
    return { error: `${field} must be a positive amount in INR.` }
  }
  if (value > 1_000_000) return { error: `${field} must be at most ₹10,00,000.` }
  return { value }
}

export default function AdvicePage() {
  const catalogs = useCatalogs()
  const schema = useMemo(() => createPredictionSchema(catalogs.data), [catalogs.data])
  const [quotedFare, setQuotedFare] = useState('')
  const [maxBudget, setMaxBudget] = useState('')
  const [risk, setRisk] = useState<RiskPreference>('medium')
  const [amountErrors, setAmountErrors] = useState<{ quote?: string; budget?: string }>({})
  const [result, setResult] = useState<AdviceResponse | null>(null)
  const [serverError, setServerError] = useState<ApiError | null>(null)

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<PredictionFormValues>({
    resolver: zodResolver(schema),
    defaultValues: emptyPredictionValues,
    mode: 'onTouched',
  })

  const airlineOptions = catalogs.data.airlines.map((value) => ({ value, label: value }))
  const cityOptions = catalogs.data.cities.map((value) => ({ value, label: value }))
  const cabinOptions = catalogs.data.cabins.map((item) => ({ value: item.cabin, label: item.cabin }))
  const stopOptions = catalogs.data.stops.map((value) => ({ value, label: stopLabel(value) }))

  const onSubmit: SubmitHandler<PredictionFormValues> = async (values) => {
    const quote = parseAmount(quotedFare, 'Quoted fare')
    const budget = parseAmount(maxBudget, 'Budget')
    if (quote.error || budget.error) {
      setAmountErrors({ quote: quote.error, budget: budget.error })
      return
    }
    setAmountErrors({})
    setServerError(null)

    const payload: AdviceRequestInput = {
      airline: values.airline,
      source_city: values.source_city,
      destination_city: values.destination_city,
      duration: values.duration as number,
      stops: values.stops,
      days_left: values.days_left as number,
      cabin: values.cabin,
      risk_preference: risk,
    }
    if (quote.value !== undefined) payload.quoted_fare = quote.value
    if (budget.value !== undefined) payload.max_budget = budget.value

    try {
      setResult(await api.advise(payload))
    } catch (error) {
      setServerError(error instanceof ApiError ? error : null)
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Step 3 of 3"
        title="Buy now or wait?"
        description="Compares the fare you were quoted with the model's estimate and its calibrated error band. The answer is a rule applied to that comparison — never a prediction of future prices."
      />

      <PageGrid>
        <Card>
          <CardHeader
            title="Trip and quote"
            description="Same itinerary the predictor accepts, plus the price you were offered."
            icon={<Scale className="size-4.5" aria-hidden="true" />}
          />
          <div className="card-pad pt-5">
            {catalogs.loading ? (
              <div className="space-y-4" aria-busy="true" aria-live="polite">
                <Skeleton className="h-[68px]" />
                <Skeleton className="h-[112px]" />
                <Skeleton className="h-[68px]" />
                <span className="sr-only">Loading supported airlines, cities and cabins…</span>
              </div>
            ) : (
              <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-5">
                {catalogs.error ? (
                  <Alert tone="warn" title="Catalogs could not be loaded">
                    Dropdowns fall back to free text and the API will reject unknown values.{' '}
                    {catalogs.error.message}
                  </Alert>
                ) : null}

                {serverError ? (
                  <Alert tone="danger" title="The API rejected this request" live>
                    <p>{serverError.message}</p>
                    <p className="mt-1 font-mono text-[11px] text-ink-500">
                      {serverError.code}
                      {serverError.status ? ` · HTTP ${serverError.status}` : null}
                    </p>
                  </Alert>
                ) : null}

                <div className="grid gap-4 sm:grid-cols-2">
                  <SelectField
                    label="Airline"
                    required
                    placeholder="Select airline"
                    options={airlineOptions}
                    error={errors.airline?.message}
                    {...register('airline')}
                  />
                  <SelectField
                    label="Cabin class"
                    required
                    placeholder="Select cabin"
                    options={cabinOptions}
                    error={errors.cabin?.message}
                    hint="Intervals are calibrated per cabin."
                    {...register('cabin')}
                  />
                  <SelectField
                    label="Origin city"
                    required
                    placeholder="Select origin"
                    options={cityOptions}
                    error={errors.source_city?.message}
                    {...register('source_city')}
                  />
                  <SelectField
                    label="Destination city"
                    required
                    placeholder="Select destination"
                    options={cityOptions}
                    error={errors.destination_city?.message}
                    {...register('destination_city')}
                  />
                  <TextField
                    label="Duration (hours)"
                    required
                    type="number"
                    inputMode="decimal"
                    step="0.01"
                    min={0.1}
                    max={60}
                    placeholder="2.17"
                    error={errors.duration?.message}
                    hint={`Model support: ${DURATION_MIN}–${DURATION_MAX} h.`}
                    {...register('duration', { valueAsNumber: true })}
                  />
                  <SelectField
                    label="Stops"
                    required
                    placeholder="Select stops"
                    options={stopOptions}
                    error={errors.stops?.message}
                    {...register('stops')}
                  />
                  <TextField
                    label="Days left before departure"
                    required
                    type="number"
                    inputMode="numeric"
                    step="1"
                    min={DAYS_LEFT_MIN}
                    max={DAYS_LEFT_MAX}
                    placeholder="15"
                    error={errors.days_left?.message}
                    hint={`Booking window: ${DAYS_LEFT_MIN}–${DAYS_LEFT_MAX} days.`}
                    {...register('days_left', { valueAsNumber: true })}
                  />
                </div>

                <fieldset className="rounded-xl border border-line bg-canvas/60 p-4">
                  <legend className="px-1 text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
                    The offer
                  </legend>
                  <div className="grid gap-4 sm:grid-cols-2">
                    <TextField
                      label="Quoted fare (INR)"
                      type="number"
                      inputMode="decimal"
                      step="0.01"
                      min={0}
                      placeholder="4100"
                      value={quotedFare}
                      onChange={(event) => setQuotedFare(event.target.value)}
                      error={amountErrors.quote}
                      hint="Optional. Without it the answer is INSUFFICIENT_EVIDENCE."
                    />
                    <TextField
                      label="Your maximum budget (INR)"
                      type="number"
                      inputMode="decimal"
                      step="0.01"
                      min={0}
                      placeholder="5000"
                      value={maxBudget}
                      onChange={(event) => setMaxBudget(event.target.value)}
                      error={amountErrors.budget}
                      hint="Optional. A quote above it cannot be recommended."
                    />
                    <SelectField
                      label="Risk preference"
                      options={[...RISK_OPTIONS]}
                      value={risk}
                      onChange={(event) => setRisk(event.target.value as RiskPreference)}
                      hint="Widens or narrows the tolerance band; the model's interval is unchanged."
                    />
                    <div className="flex items-end">
                      <p className="w-full rounded-xl border border-dashed border-line-strong px-3.5 py-2.5 text-xs leading-relaxed text-ink-500">
                        Nothing you type here is treated as an observed market price, and no booking is
                        made.
                      </p>
                    </div>
                  </div>
                </fieldset>

                <div className="flex flex-col-reverse gap-2 border-t border-line pt-5 sm:flex-row sm:items-center sm:justify-between">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      reset(emptyPredictionValues)
                      setQuotedFare('')
                      setMaxBudget('')
                      setRisk('medium')
                      setAmountErrors({})
                      setServerError(null)
                    }}
                    icon={<RotateCcw className="size-3.5" aria-hidden="true" />}
                  >
                    Clear
                  </Button>
                  <Button
                    type="submit"
                    loading={isSubmitting}
                    icon={<Lightbulb className="size-4" aria-hidden="true" />}
                    className="w-full sm:w-auto"
                  >
                    {isSubmitting ? 'Comparing…' : 'Get advice'}
                  </Button>
                </div>
              </form>
            )}
          </div>
        </Card>

        <aside className="space-y-4">
          <div aria-live="polite" aria-atomic="false" className="space-y-4">
            {result ? (
              <AdviceResult result={result} />
            ) : (
              <Card className="card-pad">
                <h2 className="text-sm font-semibold text-ink-900">How the answer is produced</h2>
                <ol className="mt-3 space-y-2 text-[13px] leading-relaxed text-ink-500">
                  <li>1. The Random Forest estimates a fare for the itinerary.</li>
                  <li>2. Its conformal interval becomes the tolerance band.</li>
                  <li>3. Your quote is compared with that band, your budget and your risk setting.</li>
                  <li>4. One documented rule fires and is returned with the numbers behind it.</li>
                </ol>
              </Card>
            )}
          </div>

          <Alert tone="info" title="What this is not">
            This is not a fare forecast. The training data has no departure date or booking timestamp,
            so the service cannot know whether prices will rise or fall. A WAIT answer means the quote
            is above the model's expectation, and nothing more.
          </Alert>
        </aside>
      </PageGrid>
    </div>
  )
}

function AdviceResult({ result }: { result: AdviceResponse }) {
  const meta = DECISION_META[result.decision]
  const Icon = meta.icon
  const prediction = result.prediction

  return (
    <>
      <Card className="card-pad" role="status">
        <div className="flex items-start gap-3">
          <Icon
            className={
              result.decision === 'book'
                ? 'mt-0.5 size-5 shrink-0 text-success-600'
                : result.decision === 'wait'
                  ? 'mt-0.5 size-5 shrink-0 text-warn-600'
                  : 'mt-0.5 size-5 shrink-0 text-brand-600'
            }
            aria-hidden="true"
          />
          <div className="min-w-0">
            <h2 className="text-base font-semibold text-ink-900">
              {meta.label}
              <span className="ml-2 text-xs font-medium text-ink-500">
                {CONFIDENCE_COPY[result.confidence] ?? result.confidence}
              </span>
            </h2>
            <p className="mt-1 text-xs leading-relaxed text-ink-500">{meta.caption}</p>
          </div>
        </div>

        <p className="mt-3 text-[13px] leading-relaxed text-ink-700">{result.rationale}</p>

        <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-4 text-[13px]">
          <div>
            <dt className="text-ink-500">Model estimate</dt>
            <dd className="tnum font-medium text-ink-900">
              {formatINRPrecise(prediction.estimated_fare)}
            </dd>
          </div>
          <div>
            <dt className="text-ink-500">Interval</dt>
            <dd className="tnum font-medium text-ink-900">
              {formatINRPrecise(prediction.lower_bound)} – {formatINRPrecise(prediction.upper_bound)}
            </dd>
          </div>
          {result.quote_comparison ? (
            <>
              <div>
                <dt className="text-ink-500">Your quote</dt>
                <dd className="tnum font-medium text-ink-900">
                  {formatINRPrecise(result.quote_comparison.quoted_fare)}
                </dd>
              </div>
              <div>
                <dt className="text-ink-500">Difference vs estimate</dt>
                <dd className="tnum font-medium text-ink-900">
                  {formatINRPrecise(result.quote_comparison.delta_inr)} (
                  {formatPercent(result.quote_comparison.delta_pct)})
                </dd>
              </div>
            </>
          ) : null}
        </dl>

        {result.potential_savings ? (
          <div className="mt-4 rounded-xl border border-warn-600/20 bg-warn-50 px-3.5 py-3">
            <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
              Possible overpayment
            </p>
            <p className="tnum mt-1 text-sm font-medium text-ink-900">
              {formatINRPrecise(result.potential_savings.low_inr)} –{' '}
              {formatINRPrecise(result.potential_savings.high_inr)}
            </p>
            <p className="mt-1 text-[11px] leading-relaxed text-ink-500">
              {result.potential_savings.note}
            </p>
          </div>
        ) : null}

        <p className="mt-4 font-mono text-[11px] break-all text-ink-400">
          {result.decision} · {result.reason_code} · {prediction.interval_method}
        </p>
      </Card>

      <Card className="card-pad">
        <h2 className="text-sm font-semibold text-ink-900">Evidence used</h2>
        <ul className="mt-3 space-y-1.5">
          {result.key_factors.map((factor) => (
            <li key={factor} className="font-mono text-[11px] leading-relaxed text-ink-500">
              {factor.replace(/_/g, ' ')}
            </li>
          ))}
        </ul>
        {result.budget.max_budget !== null ? (
          <p className="mt-3 text-[13px] text-ink-700">
            Budget {formatINRPrecise(result.budget.max_budget)} ·{' '}
            {result.budget.within_budget ? 'within budget' : 'over budget'} · headroom{' '}
            {formatINRPrecise(result.budget.headroom_inr)}
          </p>
        ) : null}
        <p className="mt-3 flex gap-2 text-[11px] leading-relaxed text-ink-400">
          <Info className="mt-0.5 size-3 shrink-0" aria-hidden="true" />
          {result.provenance.observed
            ? 'Observed market price.'
            : 'Model estimate — not an observed or live price.'}{' '}
          Model {result.provenance.model_version} · {formatDateTime(result.provenance.generated_at)} ·{' '}
          {result.persisted ? 'saved to recommendations' : 'not saved'}
        </p>
      </Card>

      <Card className="card-pad">
        <h2 className="flex items-center gap-2 text-sm font-semibold text-ink-900">
          <TriangleAlert className="size-4 text-warn-600" aria-hidden="true" />
          Limitations
        </h2>
        <ul className="mt-2 space-y-2 text-[12px] leading-relaxed text-ink-500">
          {result.limitations.map((limitation) => (
            <li key={limitation}>{limitation}</li>
          ))}
        </ul>
      </Card>
    </>
  )
}
