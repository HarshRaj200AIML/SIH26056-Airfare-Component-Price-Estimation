import { zodResolver } from '@hookform/resolvers/zod'
import { ArrowRight, PlaneTakeoff, RotateCcw, Sparkles } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useForm, type SubmitHandler } from 'react-hook-form'

import type { Catalogs } from '../../hooks/useCatalogs'
import { ApiError } from '../../lib/api/client'
import { api } from '../../lib/api/endpoints'
import type { PredictionRequestInput, PredictionResponse } from '../../lib/api/types'
import { stopLabel } from '../../lib/format'
import { Alert } from '../ui/Alert'
import { Button } from '../ui/Button'
import { SelectField, TextField } from '../ui/Field'
import {
  DAYS_LEFT_MAX,
  DAYS_LEFT_MIN,
  DURATION_MAX,
  DURATION_MIN,
  SLOT_OPTIONS,
  createPredictionSchema,
  emptyPredictionValues,
  type PredictionFormValues,
} from './schema'

interface PredictionFormProps {
  catalogs: Catalogs
  catalogsError?: ApiError | null
  onSuccess: (request: PredictionRequestInput, result: PredictionResponse) => void
}

/**
 * Server error details come in two documented shapes: model errors carry `details.field`, schema
 * errors carry `details.fields[]`. Both are normalised here so a validation failure lands on the
 * input that caused it instead of only in the top-level alert.
 */
function extractFieldIssues(error: ApiError | null): Array<{ field: string; message: string }> {
  const details = error?.details
  if (!details) return []
  if (typeof details.field === 'string') {
    return [{ field: details.field, message: error?.message ?? 'Invalid value.' }]
  }
  const fields = details.fields
  if (Array.isArray(fields)) {
    return fields.flatMap((item) => {
      if (typeof item !== 'object' || item === null) return []
      const record = item as Record<string, unknown>
      if (typeof record.field !== 'string') return []
      return [{ field: record.field, message: String(record.message ?? 'Invalid value.') }]
    })
  }
  return []
}

/**
 * Documented example from the Phase 4 API docs, used as the form's initial values: every field is
 * inside the model's trained support, so the form never starts out un-submittable or invalid.
 */
const EXAMPLE = {
  airline: 'IndiGo',
  source_city: 'Delhi',
  destination_city: 'Mumbai',
  duration: 2.17,
  stops: 'zero',
  days_left: 15,
  cabin: 'Economy',
  departure_slot: 'Morning',
  arrival_slot: 'Afternoon',
}

export function PredictionForm({ catalogs, catalogsError, onSuccess }: PredictionFormProps) {
  const schema = useMemo(() => createPredictionSchema(catalogs), [catalogs])
  const [serverError, setServerError] = useState<ApiError | null>(null)

  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<PredictionFormValues>({
    resolver: zodResolver(schema),
    defaultValues: emptyPredictionValues,
    mode: 'onTouched',
  })

  const airlineOptions = catalogs.airlines.map((value) => ({ value, label: value }))
  const cityOptions = catalogs.cities.map((value) => ({ value, label: value }))
  const cabinOptions = catalogs.cabins.map((item) => ({ value: item.cabin, label: item.cabin }))
  const stopOptions = catalogs.stops.map((value) => ({ value, label: stopLabel(value) }))
  const slotOptions = SLOT_OPTIONS.map((slot) => ({
    value: slot,
    label: slot.replace(/_/g, ' '),
  }))

  const onSubmit: SubmitHandler<PredictionFormValues> = async (values) => {
    setServerError(null)
    const payload: PredictionRequestInput = {
      airline: values.airline,
      source_city: values.source_city,
      destination_city: values.destination_city,
      duration: values.duration as number,
      stops: values.stops,
      days_left: values.days_left as number,
      cabin: values.cabin,
    }
    // Only send optional timing when chosen; the API defaults it and reports the default in warnings.
    if (values.departure_slot) payload.departure_slot = values.departure_slot
    if (values.arrival_slot) payload.arrival_slot = values.arrival_slot

    try {
      const result = await api.predict(payload)
      onSuccess(payload, result)
    } catch (error) {
      const apiError = error instanceof ApiError ? error : null
      setServerError(apiError)
      for (const issue of extractFieldIssues(apiError)) {
        if (issue.field in payload) {
          setError(issue.field as keyof PredictionFormValues, {
            type: 'server',
            message: issue.message,
          })
        }
      }
    }
  }

  return (
    <form
      onSubmit={handleSubmit(onSubmit)}
      noValidate
      className="space-y-6"
      aria-labelledby="prediction-form-heading"
    >
      <div>
        <h2 id="prediction-form-heading" className="sr-only">
          Fare estimation inputs
        </h2>

        {catalogsError ? (
          <Alert tone="warn" className="mb-5" title="Catalogs could not be loaded">
            Dropdowns fall back to free text, and the API will reject anything the model was not
            trained on. {catalogsError.message}
          </Alert>
        ) : null}

        {serverError ? (
          <Alert tone="danger" className="mb-5" title="The API rejected this request" live>
            <p>{serverError.message}</p>
            {Array.isArray(serverError.details?.allowed) ? (
              <p className="mt-1">
                Allowed values:{' '}
                <span className="font-medium">
                  {(serverError.details?.allowed as string[]).join(', ')}
                </span>
              </p>
            ) : null}
            {extractFieldIssues(serverError).length > 0 ? (
              <ul className="mt-1 space-y-0.5">
                {extractFieldIssues(serverError).map((issue) => (
                  <li key={`${issue.field}-${issue.message}`}>
                    <span className="font-medium">{issue.field}</span>: {issue.message}
                  </li>
                ))}
              </ul>
            ) : null}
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
            placeholder={catalogs.airlines.length ? 'Select airline' : 'Airline name'}
            options={airlineOptions}
            error={errors.airline?.message}
            hint="Six carriers exist in the training data."
            {...register('airline')}
          />

          <SelectField
            label="Cabin class"
            required
            placeholder={catalogs.cabins.length ? 'Select cabin' : 'Cabin'}
            options={cabinOptions}
            error={errors.cabin?.message}
            hint="Intervals are calibrated separately per cabin."
            {...register('cabin')}
          />
        </div>

        <fieldset className="mt-5 rounded-xl border border-line bg-canvas/60 p-4">
          <legend className="px-1 text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
            Route
          </legend>
          <div className="grid items-start gap-4 sm:grid-cols-[1fr_auto_1fr]">
            <SelectField
              label="Origin city"
              required
              placeholder="Select origin"
              options={cityOptions}
              error={errors.source_city?.message}
              {...register('source_city')}
            />
            <span className="hidden pt-8 text-ink-400 sm:block" aria-hidden="true">
              <ArrowRight className="size-4" />
            </span>
            <SelectField
              label="Destination city"
              required
              placeholder="Select destination"
              options={cityOptions}
              error={errors.destination_city?.message}
              {...register('destination_city')}
            />
          </div>
        </fieldset>

        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          <TextField
            label="Duration (hours)"
            required
            type="number"
            inputMode="decimal"
            step="0.01"
            min={DURATION_MIN}
            max={DURATION_MAX}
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
            hint={`Booking window in the training data: ${DAYS_LEFT_MIN}–${DAYS_LEFT_MAX} days.`}
            {...register('days_left', { valueAsNumber: true })}
          />
          <div className="flex items-end">
            <div className="w-full rounded-xl border border-dashed border-line-strong px-3.5 py-2.5 text-xs leading-relaxed text-ink-500">
              No departure date is collected: the model has no calendar, weekday or seasonal input.
            </div>
          </div>
        </div>

        <details className="mt-5 rounded-xl border border-line px-4 py-3">
          <summary className="cursor-pointer text-[13px] font-semibold text-ink-700 select-none">
            Flight timing (optional)
          </summary>
          <p className="mt-2 text-xs text-ink-500">
            If left blank the API applies its own defaults (Morning departure, Afternoon arrival) and
            lists them in the response warnings.
          </p>
          <div className="mt-3 grid gap-4 sm:grid-cols-2">
            <SelectField
              label="Departure slot"
              placeholder="API default"
              options={slotOptions}
              error={errors.departure_slot?.message}
              {...register('departure_slot')}
            />
            <SelectField
              label="Arrival slot"
              placeholder="API default"
              options={slotOptions}
              error={errors.arrival_slot?.message}
              {...register('arrival_slot')}
            />
          </div>
        </details>
      </div>

      <div className="flex flex-col-reverse gap-2 border-t border-line pt-5 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex gap-2">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              reset(emptyPredictionValues)
              setServerError(null)
            }}
            icon={<RotateCcw className="size-3.5" aria-hidden="true" />}
          >
            Clear
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              reset(EXAMPLE)
              setServerError(null)
            }}
            icon={<Sparkles className="size-3.5" aria-hidden="true" />}
          >
            Load example
          </Button>
        </div>
        <Button
          type="submit"
          loading={isSubmitting}
          icon={<PlaneTakeoff className="size-4" aria-hidden="true" />}
          className="w-full sm:w-auto"
        >
          {isSubmitting ? 'Estimating…' : 'Estimate fare'}
        </Button>
      </div>
    </form>
  )
}
