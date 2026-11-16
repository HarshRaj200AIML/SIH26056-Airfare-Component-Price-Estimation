import { Info, TrendingDown, TrendingUp, Wallet } from 'lucide-react'

import type { PredictionResponse } from '../../lib/api/types'
import { formatDateTime, formatINRPrecise, stopLabel } from '../../lib/format'
import { Badge } from '../ui/Badge'
import { IntervalBand } from './IntervalBand'

/** The headline estimate. Every figure here comes straight from the `/predict` payload. */
export function FareSummary({ result }: { result: PredictionResponse }) {
  const { prediction, resolved_inputs: inputs, model } = result

  return (
    <section className="card overflow-hidden" aria-labelledby="fare-heading">
      <div className="bg-gradient-to-br from-brand-50 via-brand-50/60 to-surface px-5 py-6 sm:px-7 sm:py-7">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className="grid size-9 place-items-center rounded-xl bg-white text-brand-700 shadow-sm">
              <Wallet className="size-4.5" aria-hidden="true" />
            </span>
            <div>
              <p className="text-[11px] font-semibold tracking-wider text-brand-700 uppercase">
                Estimated airfare
              </p>
              <p className="text-[11px] text-ink-500">Model estimate · Indian rupees</p>
            </div>
          </div>
          <Badge tone="brand">{model.version}</Badge>
        </div>

        <p id="fare-heading" className="tnum mt-5 text-4xl font-semibold tracking-tight text-ink-900 sm:text-5xl">
          {formatINRPrecise(prediction.estimated_fare)}
        </p>
        <p className="mt-1 text-sm text-ink-700">
          {inputs.source_city} → {inputs.destination_city}
          <span className="mx-2 text-line-strong" aria-hidden="true">
            |
          </span>
          {inputs.airline}
          <span className="mx-2 text-line-strong" aria-hidden="true">
            |
          </span>
          {inputs.cabin}
          <span className="mx-2 text-line-strong" aria-hidden="true">
            |
          </span>
          {stopLabel(inputs.stops)}
        </p>
      </div>

      <div className="border-t border-line px-5 py-5 sm:px-7">
        <div className="grid gap-6 sm:grid-cols-2">
          <IntervalBand estimate={prediction} />
          <dl className="grid grid-cols-2 gap-4 self-start sm:border-l sm:border-line sm:pl-6">
            <div>
              <dt className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">Lower bound</dt>
              <dd className="tnum mt-1 text-lg font-semibold text-ink-900">
                <TrendingDown className="mr-1 inline size-4 text-success-600" aria-hidden="true" />
                {prediction.lower_bound !== null ? formatINRPrecise(prediction.lower_bound) : '—'}
              </dd>
            </div>
            <div>
              <dt className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">Upper bound</dt>
              <dd className="tnum mt-1 text-lg font-semibold text-ink-900">
                <TrendingUp className="mr-1 inline size-4 text-danger-600" aria-hidden="true" />
                {prediction.upper_bound !== null ? formatINRPrecise(prediction.upper_bound) : '—'}
              </dd>
            </div>
            <div>
              <dt className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">Model</dt>
              <dd className="mt-1 text-sm font-medium text-ink-900">
                {model.name}
                <span className="block text-xs font-normal text-ink-500">{model.family} family</span>
              </dd>
            </div>
            <div>
              <dt className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">Generated</dt>
              <dd className="mt-1 text-sm font-medium text-ink-900">{formatDateTime(result.created_at)}</dd>
            </div>
          </dl>
        </div>

        <div className="mt-6 flex gap-3 rounded-xl border border-line bg-canvas px-4 py-3">
          <Info className="mt-0.5 size-4 shrink-0 text-ink-500" aria-hidden="true" />
          <p className="text-[12px] leading-relaxed text-ink-700">{result.disclaimer}</p>
        </div>
      </div>
    </section>
  )
}
