import { Info, ShieldAlert, TriangleAlert } from 'lucide-react'

import { Badge } from '../ui/Badge'
import { Card, CardBody, CardHeader } from '../ui/Card'
import type { ReliabilityAssessment } from '../../lib/api/types'
import { formatINR, formatNumber, formatPercent } from '../../lib/format'

const TONE: Record<string, 'success' | 'warn' | 'danger' | 'neutral'> = {
  HIGH: 'success',
  MODERATE: 'warn',
  LOW: 'danger',
  INSUFFICIENT_EVIDENCE: 'neutral',
  UNSUPPORTED_INPUT: 'danger',
}

export function ReliabilityCategoryBadge({ category }: { category: string }) {
  const label = category.replace(/_/g, ' ').toLowerCase()
  return <Badge tone={TONE[category] ?? 'neutral'}>{label}</Badge>
}

/**
 * Phase 25 reliability block for the prediction result.
 *
 * The category is historical-evidence descriptive, never a probability, so the panel never renders
 * a percentage next to it. The interval keeps its nominal level and measured coverage visible.
 */
export function ReliabilityPanel({ assessment }: { assessment: ReliabilityAssessment }) {
  const interval = assessment.prediction_interval
  const flags = assessment.ood?.flags ?? []

  return (
    <Card>
      <CardHeader
        title="Reliability of this estimate"
        description="Historical evidence for this route, airline and cabin. A category, not a probability."
        icon={<Info className="size-4" aria-hidden="true" />}
        actions={<ReliabilityCategoryBadge category={assessment.reliability_category} />}
      />
      <CardBody className="space-y-4 text-sm text-ink-700">
        <p className="leading-relaxed">{assessment.explanation}</p>

        {interval ? (
          <div>
            <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
              Empirical interval ({formatPercent(interval.level * 100, 0)} nominal)
            </p>
            <p className="tnum mt-1 text-lg font-semibold text-ink-900">
              {formatINR(interval.lower)} – {formatINR(interval.upper)}
            </p>
            <p className="mt-1 text-xs leading-relaxed text-ink-500">
              ±{formatINR(interval.half_width_inr)} · measured coverage{' '}
              {formatPercent(interval.measured_coverage_pct, 2)} on the test split. {interval.note}
            </p>
          </div>
        ) : (
          <p className="flex items-start gap-2 text-xs leading-relaxed text-ink-500">
            <TriangleAlert className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
            No validated interval is available for this cabin; no width is invented.
          </p>
        )}

        {assessment.segment ? (
          <div>
            <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
              Evidence used
            </p>
            <p className="mt-1">
              {assessment.segment.level.replace(/_/g, ' ')}:{' '}
              <span className="font-medium">{assessment.segment.group}</span>
            </p>
            <p className="mt-1 text-xs text-ink-500">
              n = {formatNumber(assessment.segment.n)} · MAE{' '}
              {formatINR(assessment.segment.mae)} · bias{' '}
              {formatINR(assessment.segment.bias)} ·{' '}
              {assessment.segment.reliability_status}
            </p>
          </div>
        ) : (
          <p className="text-xs text-ink-500">
            No segment with enough observations matched this itinerary.
          </p>
        )}

        {assessment.route_context?.weak ? (
          <p className="flex items-start gap-2 rounded-lg bg-amber-50 px-3 py-2 text-xs leading-relaxed text-amber-900">
            <TriangleAlert className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
            <span>
              Route-level evidence is weak: {assessment.route_context.route} has a historical MAE
              of {formatINR(assessment.route_context.mae)} over{' '}
              {formatNumber(assessment.route_context.n)} test rows. This itinerary&apos;s more
              specific slice is shown above; the route warning still applies.
            </span>
          </p>
        ) : null}

        {flags.length > 0 ? (
          <div>
            <p className="flex items-center gap-2 text-[11px] font-semibold tracking-wider text-amber-800 uppercase">
              <ShieldAlert className="size-3.5" aria-hidden="true" />
              Input warnings
            </p>
            <ul className="mt-1 space-y-1 text-xs leading-relaxed text-ink-600">
              {flags.map((flag) => (
                <li key={`${flag.dimension}-${String(flag.value)}`}>
                  <span className="font-medium">{flag.dimension}</span> ({flag.kind},{' '}
                  {flag.severity}): {flag.explanation}
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        <p className="text-xs leading-relaxed text-ink-500">
          {assessment.fallback.reason} Evidence version{' '}
          <span className="font-mono">{assessment.evidence_version}</span>.
        </p>
      </CardBody>
    </Card>
  )
}
