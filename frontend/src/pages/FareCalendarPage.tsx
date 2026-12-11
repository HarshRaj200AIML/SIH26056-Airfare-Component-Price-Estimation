import { zodResolver } from '@hookform/resolvers/zod'
import { CalendarDays, Info, RotateCcw, TriangleAlert } from 'lucide-react'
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
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card, CardHeader } from '../components/ui/Card'
import { SelectField, TextField } from '../components/ui/Field'
import { EmptyState, Skeleton } from '../components/ui/Feedback'
import { PageHeader } from '../components/ui/PageHeader'
import { useCatalogs } from '../hooks/useCatalogs'
import { ApiError } from '../lib/api/client'
import { api } from '../lib/api/endpoints'
import type {
  CalendarWindow,
  FareCalendarRequestInput,
  FareCalendarResponse,
} from '../lib/api/types'
import { formatDateTime, formatINR, formatINRPrecise, formatPercent, stopLabel } from '../lib/format'

/** Mirrors `DEFAULT_WINDOWS` on the backend; any subset can be sent. */
const PRESET_WINDOWS = [1, 7, 14, 21, 28, 35, 42, 49] as const

/** Width of a band relative to its estimate above which the row is labelled uninformative. */
const WIDE_INTERVAL_RATIO = 1.5

const CONFIDENCE_LABEL: Record<string, string> = {
  high: 'narrow band',
  medium: 'moderate band',
  low: 'wide band',
  unknown: 'band unknown',
}

function intervalWidthRatio(window: CalendarWindow): number | null {
  if (window.lower_bound === null || window.upper_bound === null || window.estimated_fare <= 0) {
    return null
  }
  return (window.upper_bound - window.lower_bound) / window.estimated_fare
}

export default function FareCalendarPage() {
  const catalogs = useCatalogs()
  const schema = useMemo(() => createPredictionSchema(catalogs.data), [catalogs.data])
  const [days, setDays] = useState<number[]>([...PRESET_WINDOWS])
  const [result, setResult] = useState<FareCalendarResponse | null>(null)
  const [serverError, setServerError] = useState<ApiError | null>(null)

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<PredictionFormValues>({
    resolver: zodResolver(schema),
    // `days_left` is required by the shared prediction schema but is not a scalar here: the window
    // list below is what gets sent, so the field never leaves the form.
    defaultValues: { ...emptyPredictionValues, days_left: 15 },
    mode: 'onTouched',
  })

  const airlineOptions = catalogs.data.airlines.map((value) => ({ value, label: value }))
  const cityOptions = catalogs.data.cities.map((value) => ({ value, label: value }))
  const cabinOptions = catalogs.data.cabins.map((item) => ({ value: item.cabin, label: item.cabin }))
  const stopOptions = catalogs.data.stops.map((value) => ({ value, label: stopLabel(value) }))

  const toggleDay = (day: number) => {
    setDays((current) =>
      current.includes(day)
        ? current.filter((value) => value !== day)
        : [...current, day].sort((a, b) => a - b),
    )
  }

  const onSubmit: SubmitHandler<PredictionFormValues> = async (values) => {
    if (days.length === 0) return
    setServerError(null)

    const payload: FareCalendarRequestInput = {
      airline: values.airline,
      source_city: values.source_city,
      destination_city: values.destination_city,
      duration: values.duration as number,
      stops: values.stops,
      cabin: values.cabin,
      days_left: [...days].sort((a, b) => a - b),
    }

    try {
      setResult(await api.fareCalendar(payload))
    } catch (error) {
      setServerError(error instanceof ApiError ? error : null)
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Booking windows"
        title="Smart Fare Calendar"
        description="Compares the model's estimate for one itinerary across booking windows — how many days before departure you would book. It is a comparison of model estimates, not a calendar of dates."
      />

      <div className="grid min-w-0 gap-5 lg:grid-cols-[minmax(0,1fr)_340px] lg:items-start [&>*]:min-w-0">
        <Card>
          <CardHeader
            title="Trip and booking windows"
            description="Same itinerary for every window; only days before departure changes."
            icon={<CalendarDays className="size-4.5" aria-hidden="true" />}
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
                </div>

                <fieldset className="min-w-0 rounded-xl border border-line bg-canvas/60 p-4">
                  <legend className="px-1 text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
                    Booking windows to compare
                  </legend>
                  <p className="mb-3 text-[12px] leading-relaxed text-ink-500">
                    Days before departure, {DAYS_LEFT_MIN}–{DAYS_LEFT_MAX} — the range the model was
                    trained on.
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {PRESET_WINDOWS.map((day) => {
                      const selected = days.includes(day)
                      return (
                        <label
                          key={day}
                          className={
                            selected
                              ? 'flex cursor-pointer items-center gap-2 rounded-lg border border-brand-300 bg-brand-50 px-3 py-1.5 text-[13px] font-medium text-brand-700'
                              : 'flex cursor-pointer items-center gap-2 rounded-lg border border-line bg-surface px-3 py-1.5 text-[13px] font-medium text-ink-600'
                          }
                        >
                          <input
                            type="checkbox"
                            className="size-3.5 accent-brand-600"
                            checked={selected}
                            onChange={() => toggleDay(day)}
                          />
                          {day} d
                        </label>
                      )
                    })}
                  </div>
                  {days.length === 0 ? (
                    <p className="field-error mt-2">Select at least one booking window.</p>
                  ) : null}
                </fieldset>

                <div className="flex flex-col-reverse gap-2 border-t border-line pt-5 sm:flex-row sm:items-center sm:justify-between">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      reset({ ...emptyPredictionValues, days_left: 15 })
                      setDays([...PRESET_WINDOWS])
                      setServerError(null)
                      setResult(null)
                    }}
                    icon={<RotateCcw className="size-3.5" aria-hidden="true" />}
                  >
                    Clear
                  </Button>
                  <Button
                    type="submit"
                    loading={isSubmitting}
                    disabled={days.length === 0}
                    icon={<CalendarDays className="size-4" aria-hidden="true" />}
                    className="w-full sm:w-auto"
                  >
                    {isSubmitting ? 'Comparing…' : 'Compare windows'}
                  </Button>
                </div>
              </form>
            )}
          </div>
        </Card>

        <aside className="space-y-4">
          <Card className="card-pad">
            <h2 className="text-sm font-semibold text-ink-900">What each row is</h2>
            <ol className="mt-3 space-y-2 text-[13px] leading-relaxed text-ink-500">
              <li>1. The served model estimates the fare once per selected booking window.</li>
              <li>2. Each estimate keeps its own conformal interval — model error, not a fare range.</li>
              <li>3. Rows are ranked by estimate; ties go to the smaller days_left.</li>
              <li>4. If another window&apos;s interval overlaps the lowest one, the ranking is inside
                the model&apos;s own error and the page says so.</li>
            </ol>
          </Card>

          <Alert tone="info" title="What this is not">
            There is no departure date in the training data, so this is not a date calendar: no
            weekday, month, season, holiday or festival effect is modelled, and no fare-drop
            probability is produced. The lowest window is the lowest model estimate among the windows
            you chose — not a guarantee that booking then is cheapest.
          </Alert>
        </aside>
      </div>

      <div aria-live="polite" aria-atomic="false" className="space-y-5">
        {result ? (
          <CalendarResult result={result} />
        ) : (
          <EmptyState
            title="No comparison yet"
            description="Choose an itinerary and the booking windows to compare, then run the comparison. Every row is a model estimate with its own interval — nothing is pre-filled."
            icon={<CalendarDays className="size-5" aria-hidden="true" />}
          />
        )}
      </div>
    </div>
  )
}

function CalendarResult({ result }: { result: FareCalendarResponse }) {
  const lowest = result.summary.lowest
  const wideWindows = result.windows.filter((window) => {
    const ratio = intervalWidthRatio(window)
    return ratio !== null && ratio > WIDE_INTERVAL_RATIO
  })

  return (
    <>
      <Card className="card-pad" role="status">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
              Lowest model estimate
            </p>
            {lowest ? (
              <>
                <p className="tnum mt-1 text-2xl font-semibold text-ink-900">
                  {formatINRPrecise(lowest.estimated_fare)}
                  <span className="ml-2 text-sm font-medium text-ink-500">
                    at {lowest.days_left} days before departure
                  </span>
                </p>
                <p className="tnum mt-1 text-[13px] text-ink-500">
                  Interval {formatINRPrecise(lowest.lower_bound)} –{' '}
                  {formatINRPrecise(lowest.upper_bound)} · {CONFIDENCE_LABEL[lowest.confidence] ?? lowest.confidence}
                </p>
              </>
            ) : (
              <p className="mt-1 text-sm text-ink-500">No window was compared.</p>
            )}
          </div>
          <Badge tone={result.summary.meaningful_difference ? 'success' : 'warn'}>
            {result.summary.meaningful_difference
              ? 'Ranking survives the model error'
              : 'Ranking is inside the model error'}
          </Badge>
        </div>

        <p className="mt-3 text-[13px] leading-relaxed text-ink-700">
          {result.summary.comparison_note}
        </p>

        <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-4 text-[13px] sm:grid-cols-4">
          <div>
            <dt className="text-ink-500">Windows compared</dt>
            <dd className="tnum font-medium text-ink-900">{result.summary.windows_compared}</dd>
          </div>
          <div>
            <dt className="text-ink-500">Span across windows</dt>
            <dd className="tnum font-medium text-ink-900">
              {formatINR(result.summary.span_inr)} ({formatPercent(result.summary.span_pct)})
            </dd>
          </div>
          <div>
            <dt className="text-ink-500">Highest window</dt>
            <dd className="tnum font-medium text-ink-900">
              {result.summary.highest
                ? `${result.summary.highest.days_left} d · ${formatINR(result.summary.highest.estimated_fare)}`
                : '—'}
            </dd>
          </div>
          <div>
            <dt className="text-ink-500">Axis</dt>
            <dd className="font-medium text-ink-900">days before departure</dd>
          </div>
        </dl>

        <p className="mt-4 font-mono text-[11px] break-all text-ink-400">
          {result.axis} · date effects {result.date_effects_available ? 'available' : 'not available'} ·{' '}
          {result.summary.ranking_method} · model {result.model.version}
        </p>
      </Card>

      <Card>
        <CardHeader
          title="Booking window comparison — days before departure"
          description="Every bar is one booking window: the dot is the model estimate, the band is its conformal interval. The lowest estimate is outlined."
        />
        <div className="card-pad pt-5">
          <FareWindowChart windows={result.windows} />

          <div className="mt-6 overflow-x-auto">
            <table className="w-full min-w-[560px] border-collapse text-[13px]">
              <caption className="sr-only">
                Model estimates and conformal intervals per booking window, ranked by estimate.
              </caption>
              <thead>
                <tr className="border-b border-line text-left text-[11px] tracking-wider text-ink-500 uppercase">
                  <th scope="col" className="py-2 pr-3 font-semibold">Days before departure</th>
                  <th scope="col" className="py-2 pr-3 font-semibold">Estimate</th>
                  <th scope="col" className="py-2 pr-3 font-semibold">Interval</th>
                  <th scope="col" className="py-2 pr-3 font-semibold">Rank</th>
                  <th scope="col" className="py-2 pr-3 font-semibold">vs lowest</th>
                  <th scope="col" className="py-2 font-semibold">Band</th>
                </tr>
              </thead>
              <tbody>
                {result.windows.map((window) => (
                  <tr
                    key={window.days_left}
                    className={
                      window.is_lowest
                        ? 'border-b border-line bg-brand-50/60 last:border-0'
                        : 'border-b border-line last:border-0'
                    }
                  >
                    <td className="py-2.5 pr-3 font-medium text-ink-900">
                      {window.days_left} d
                      {window.is_lowest ? (
                        <Badge tone="brand" className="ml-2">lowest</Badge>
                      ) : null}
                      {window.overlaps_lowest_interval ? (
                        <span className="ml-2 text-[11px] text-ink-400">overlaps lowest</span>
                      ) : null}
                    </td>
                    <td className="tnum py-2.5 pr-3 text-ink-900">
                      {formatINRPrecise(window.estimated_fare)}
                    </td>
                    <td className="tnum py-2.5 pr-3 text-ink-600">
                      {formatINRPrecise(window.lower_bound)} – {formatINRPrecise(window.upper_bound)}
                    </td>
                    <td className="tnum py-2.5 pr-3 text-ink-600">#{window.rank}</td>
                    <td className="tnum py-2.5 pr-3 text-ink-600">
                      {window.is_lowest
                        ? '—'
                        : `${formatINR(window.difference_from_lowest_inr)} (${formatPercent(window.difference_from_lowest_pct)})`}
                    </td>
                    <td className="py-2.5 text-ink-600">
                      {CONFIDENCE_LABEL[window.confidence] ?? window.confidence}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {wideWindows.length > 0 ? (
            <Alert
              tone="warn"
              title={`${wideWindows.length} of ${result.windows.length} windows have a wide interval`}
              className="mt-4"
              live
            >
              For {wideWindows.map((window) => `${window.days_left} d`).join(', ')} the interval is
              wider than {WIDE_INTERVAL_RATIO}× the estimate. Those estimates cannot separate windows,
              so they are shown as they are rather than hidden or narrowed.
            </Alert>
          ) : null}

          <p className="mt-4 flex gap-2 text-[11px] leading-relaxed text-ink-400">
            <Info className="mt-0.5 size-3 shrink-0" aria-hidden="true" />
            {result.summary.indistinguishable_from_lowest.length > 0
              ? `Intervals overlapping the lowest window: ${result.summary.indistinguishable_from_lowest.map((day) => `${day} d`).join(', ')}.`
              : 'No other window’s interval overlaps the lowest window.'}{' '}
            {result.methodology}
          </p>
        </div>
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
        <p className="mt-3 text-[11px] leading-relaxed text-ink-400">
          Model {result.provenance.model_version} · {formatDateTime(result.provenance.generated_at)} ·{' '}
          {result.provenance.observed ? 'observed price' : 'model estimate — not an observed or live price'}
        </p>
      </Card>
    </>
  )
}

/**
 * Hand-rolled bar chart: one row per window, the band drawn behind the estimate. Deliberately not a
 * charting library - the axis label, the band and the estimate are the whole message, and this keeps
 * the rendering deterministic in tests.
 */
function FareWindowChart({ windows }: { windows: CalendarWindow[] }) {
  const ordered = [...windows].sort((a, b) => a.days_left - b.days_left)
  const points = ordered.flatMap((window) => [
    window.lower_bound ?? window.estimated_fare,
    window.upper_bound ?? window.estimated_fare,
    window.estimated_fare,
  ])
  const min = Math.min(...points)
  const max = Math.max(...points)
  const span = max - min || 1
  const position = (value: number) => ((value - min) / span) * 100

  return (
    <div
      role="img"
      aria-label={`Model estimate and interval for ${ordered.length} booking windows, from ${ordered[0]?.days_left} to ${ordered[ordered.length - 1]?.days_left} days before departure`}
      className="space-y-2"
    >
      <div className="flex items-center justify-between text-[11px] text-ink-400">
        <span>{formatINR(min)}</span>
        <span>estimate · interval</span>
        <span>{formatINR(max)}</span>
      </div>
      {ordered.map((window) => {
        const lower = position(window.lower_bound ?? window.estimated_fare)
        const upper = position(window.upper_bound ?? window.estimated_fare)
        return (
          <div key={window.days_left} className="flex min-w-0 items-center gap-3">
            <span className="tnum w-10 shrink-0 text-right text-[11px] text-ink-500">
              {window.days_left} d
            </span>
            <div
              className={
                window.is_lowest
                  ? 'relative h-6 min-w-0 flex-1 rounded-md bg-brand-50 ring-1 ring-brand-300'
                  : 'relative h-6 min-w-0 flex-1 rounded-md bg-canvas'
              }
            >
              <div
                className="absolute inset-y-1.5 rounded-sm bg-brand-200/80"
                style={{ left: `${lower}%`, width: `${Math.max(upper - lower, 0.8)}%` }}
              />
              <div
                className={
                  window.is_lowest
                    ? 'absolute top-1/2 size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-brand-700'
                    : 'absolute top-1/2 size-2 -translate-x-1/2 -translate-y-1/2 rounded-full bg-ink-500'
                }
                style={{ left: `${position(window.estimated_fare)}%` }}
              />
            </div>
            <span className="tnum w-20 shrink-0 text-right text-[11px] text-ink-600">
              {formatINR(window.estimated_fare)}
            </span>
          </div>
        )
      })}
    </div>
  )
}
