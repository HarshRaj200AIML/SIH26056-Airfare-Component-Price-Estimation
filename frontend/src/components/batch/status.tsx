import { Badge, type BadgeTone } from '../ui/Badge'
import type { BatchRowStatus } from '../../lib/api/types'

const TONES: Record<BatchRowStatus, BadgeTone> = {
  valid: 'neutral',
  warning: 'warn',
  invalid: 'danger',
  predicted: 'success',
  prediction_failed: 'danger',
}

export const ROW_STATUS_LABEL: Record<BatchRowStatus, string> = {
  valid: 'Valid (not predicted)',
  warning: 'Valid with warnings',
  invalid: 'Invalid',
  predicted: 'Predicted',
  prediction_failed: 'Prediction failed',
}

export function RowStatusBadge({ status }: { status: BatchRowStatus }) {
  return <Badge tone={TONES[status]}>{ROW_STATUS_LABEL[status] ?? status}</Badge>
}
