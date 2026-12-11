import { Info, Route as RouteIcon } from 'lucide-react'

import { Badge } from '../ui/Badge'
import { Card, CardHeader } from '../ui/Card'
import { Skeleton } from '../ui/Feedback'
import { useAsync } from '../../hooks/useAsync'
import { api } from '../../lib/api/endpoints'
import { formatINR, formatNumber } from '../../lib/format'

/**
 * Phase 26: recorded context for the estimated itinerary.
 *
 * Additive and read-only. It never replaces the estimate, never changes the interval and never
 * changes a Buy/Wait recommendation — it only places the recorded route/window statistics beside the
 * model's estimate, with the difference explained.
 */
export function HistoricalContextPanel({
  source,
  destination,
  daysLeft,
  cabin,
  estimatedFare,
}: {
  source?: string
  destination?: string
  daysLeft?: number
  cabin?: string
  estimatedFare?: number | null
}) {
  const enabled = Boolean(source && destination)
  const route = useAsync(
    (signal) => api.temporalRouteDetail(source ?? '', destination ?? '', { signal }),
    [source, destination],
    { enabled },
  )
  const windows = useAsync(
    (signal) => api.temporalBookingWindows({ cabin: cabin || undefined }, { signal }),
    [cabin],
    { enabled },
  )

  if (!enabled) return null

  if (route.loading || windows.loading) {
    return (
      <Card className="p-5" aria-busy="true">
        <Skeleton className="h-5 w-48" />
        <Skeleton className="mt-3 h-16 w-full" />
      </Card>
    )
  }

  // Evidence is optional: a missing artifact or an unrecorded route must not disturb the result page.
  if (route.error || windows.error || !route.data) return null

  const windowBucket =
    daysLeft === undefined
      ? undefined
      : windows.data?.buckets.find(
          (bucket) => daysLeft >= bucket.min_days && daysLeft <= bucket.max_days,
        )
  const delta =
    estimatedFare != null && route.data.median != null
      ? Number(estimatedFare) - Number(route.data.median)
      : null

  return (
    <Card>
      <CardHeader
        title="Historical context"
        description="Recorded fares for this route and booking window. These are historical observations, not a live price and not a second prediction."
        icon={<RouteIcon className="size-4.5" aria-hidden="true" />}
        actions={<Badge tone="neutral">Phase 26 · read-only</Badge>}
      />
      <div className="card-pad grid gap-4 pt-4 sm:grid-cols-2">
        <div className="rounded-xl border border-line bg-surface/60 p-4">
          <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
            {route.data.route_id} recorded median
          </p>
          <p className="tnum mt-1 text-lg font-semibold text-ink-900">
            {formatINR(route.data.median)}
          </p>
          <p className="mt-1 text-xs text-ink-500">
            P25–P75 {formatINR(route.data.p25)} – {formatINR(route.data.p75)} ·{' '}
            {formatNumber(route.data.n)} observations
          </p>
          {route.data.reliability?.category === 'LOW' ? (
            <p className="mt-2 text-xs font-medium text-warn-600">
              Phase 25 rates this route LOW reliability; the recorded statistics are descriptive only.
            </p>
          ) : null}
        </div>

        <div className="rounded-xl border border-line bg-surface/60 p-4">
          <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
            Booking-window context {cabin ? `· ${cabin}` : ''}
          </p>
          {windowBucket && windowBucket.n > 0 ? (
            <>
              <p className="tnum mt-1 text-lg font-semibold text-ink-900">
                {formatINR(windowBucket.median)}
              </p>
              <p className="mt-1 text-xs text-ink-500">
                {windowBucket.label} · {formatNumber(windowBucket.n)} observations · P25–P75{' '}
                {formatINR(windowBucket.p25)} – {formatINR(windowBucket.p75)}
              </p>
            </>
          ) : (
            <p className="mt-2 text-[13px] text-ink-500">
              No recorded observations in this booking window for the selected cabin.
            </p>
          )}
        </div>

        <div className="sm:col-span-2">
          <p className="flex items-start gap-2 text-[13px] leading-relaxed text-ink-600">
            <Info className="mt-0.5 size-4 shrink-0 text-brand-600" aria-hidden="true" />
            <span>
              {delta == null
                ? 'The estimate and the recorded median describe different things: the estimate is a model output for these exact inputs, the median is the centre of recorded fares for the route.'
                : `The estimate differs from the route's recorded median by ${formatINR(Math.abs(delta))} (${delta >= 0 ? 'above' : 'below'}). The model conditions on all inputs — airline, duration, stops, departure slot and the booking window — whereas the median aggregates every recorded itinerary on the route.`}{' '}
              days_left is a booking window, not a date, so no seasonal or future movement is implied.
            </span>
          </p>
        </div>
      </div>
    </Card>
  )
}
