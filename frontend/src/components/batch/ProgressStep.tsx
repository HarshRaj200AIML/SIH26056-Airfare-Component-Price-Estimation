import { Loader2 } from 'lucide-react'

import { formatNumber } from '../../lib/format'
import { Alert } from '../ui/Alert'
import { Card } from '../ui/Card'

interface ProgressStepProps {
  rows: number
  maxSeconds: number
}

export function ProgressStep({ rows, maxSeconds }: ProgressStepProps) {
  return (
    <Card>
      <div className="flex flex-col items-center gap-4 px-6 py-16 text-center" role="status" aria-live="polite">
        <Loader2 className="size-7 animate-spin text-brand-600" aria-hidden="true" />
        <div>
          <p className="text-base font-semibold text-ink-900">Predicting {formatNumber(rows)} rows</p>
          <p className="mt-1 max-w-xl text-[13px] leading-relaxed text-ink-500">
            The model is running in this request. It is a synchronous call, so there is no
            server-reported percentage to show — this screen marks the wait, not simulated progress.
          </p>
        </div>
        <p className="text-xs text-ink-400">
          The server stops after {maxSeconds} seconds and reports any rows it could not finish.
        </p>
      </div>
      <div className="px-5 pb-5">
        <Alert tone="info">
          Keep this tab open. A 500-row file typically takes a few seconds on this model.
        </Alert>
      </div>
    </Card>
  )
}
