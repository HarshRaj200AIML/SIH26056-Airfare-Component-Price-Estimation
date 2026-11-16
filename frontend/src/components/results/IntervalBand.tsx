import { Badge } from '../ui/Badge'
import { formatINR, formatPercent } from '../../lib/format'
import type { FareEstimate } from '../../lib/api/types'

/**
 * Draws the conformal interval around the point estimate.
 *
 * The band shows model error on the training corpus — the caption repeats the API's own note so the
 * UI can never imply a guaranteed fare.
 */
export function IntervalBand({ estimate }: { estimate: FareEstimate }) {
  const { estimated_fare, lower_bound, upper_bound } = estimate
  const hasBand = lower_bound !== null && upper_bound !== null && upper_bound > lower_bound
  const position = hasBand
    ? Math.min(100, Math.max(0, ((estimated_fare - lower_bound!) / (upper_bound! - lower_bound!)) * 100))
    : 50

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
          Prediction interval
        </p>
        {estimate.interval_nominal_coverage ? (
          <Badge tone="brand">{formatPercent(estimate.interval_nominal_coverage * 100, 0)} target</Badge>
        ) : null}
      </div>

      {hasBand ? (
        <>
          <div className="relative mt-4 h-3 rounded-full bg-gradient-to-r from-brand-100 via-brand-200 to-brand-100">
            <div
              className="absolute top-1/2 h-5 w-5 -translate-x-1/2 -translate-y-1/2 rounded-full border-[3px] border-white bg-brand-600 shadow"
              style={{ left: `${position}%` }}
              aria-hidden="true"
            />
          </div>
          <div className="tnum mt-2 flex justify-between text-xs font-medium text-ink-500">
            <span>{formatINR(lower_bound)}</span>
            <span className="text-ink-900">{formatINR(estimated_fare)}</span>
            <span>{formatINR(upper_bound)}</span>
          </div>
          <p className="mt-3 text-xs leading-relaxed text-ink-500">
            {estimate.interval_method}
            {estimate.interval_empirical_coverage_pct !== null
              ? ` · ${formatPercent(estimate.interval_empirical_coverage_pct, 2)} measured coverage on the test split`
              : ''}
            . {estimate.interval_note}
          </p>
        </>
      ) : (
        <p className="mt-3 text-sm text-ink-500">
          The API did not return bounds for this estimate, so only the point estimate is shown.
        </p>
      )}
    </div>
  )
}
