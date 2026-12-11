import { ArrowLeft, Download, Play } from 'lucide-react'

import type { BatchUploadResponse } from '../../lib/api/types'
import { formatNumber } from '../../lib/format'
import { Alert } from '../ui/Alert'
import { Button } from '../ui/Button'
import { Card, CardHeader, StatCard } from '../ui/Card'
import { EmptyState } from '../ui/Feedback'
import { RowStatusBadge } from './status'

interface ValidationStepProps {
  job: BatchUploadResponse
  busy: boolean
  onBack: () => void
  onRun: () => void
  onDownloadErrors: () => void
  downloadBusy: boolean
}

export function ValidationStep({
  job,
  busy,
  onBack,
  onRun,
  onDownloadErrors,
  downloadBusy,
}: ValidationStepProps) {
  const summary = job.validation
  const problemRows = job.issues.filter(
    (row) => row.status === 'invalid' || row.status === 'prediction_failed',
  )
  const predictRows = summary.valid_rows + summary.warning_rows

  return (
    <div className="space-y-5">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Data rows" value={formatNumber(summary.total_rows)} hint="Blank rows skipped" />
        <StatCard label="Predictable" value={formatNumber(predictRows)} hint="Valid, including warnings" />
        <StatCard label="Invalid" value={formatNumber(summary.invalid_rows)} hint="Kept and explained" />
        <StatCard label="Blank rows skipped" value={formatNumber(summary.blank_rows)} />
      </div>

      {summary.invalid_rows > 0 ? (
        <Alert tone="warn" title={`${summary.invalid_rows} rows cannot be predicted`}>
          They stay in the report with their reasons and their original row numbers — nothing is
          silently dropped. The other rows are still predicted.
        </Alert>
      ) : (
        <Alert tone="success" title="Every row passed validation">
          No row will be skipped. Rows that omit the optional time slots are predicted with the
          model's documented defaults and marked as having warnings.
        </Alert>
      )}

      <Card>
        <CardHeader
          title="Rows that need attention"
          description="Row numbers refer to the data (row 1 is the first data row); file row counts the header."
          actions={
            problemRows.length ? (
              <Button
                size="sm"
                variant="secondary"
                loading={downloadBusy}
                onClick={onDownloadErrors}
                icon={<Download className="size-3.5" aria-hidden="true" />}
              >
                Download issues CSV
              </Button>
            ) : null
          }
        />

        <div className="card-pad pt-5">
          {problemRows.length === 0 ? (
            <EmptyState
              title="No invalid rows"
              description="There is nothing to fix in this file. Run the prediction to see results."
            />
          ) : (
            <>
              <div className="overflow-x-auto rounded-xl border border-line">
                <table className="w-full min-w-[720px] text-left text-[13px]">
                  <thead className="bg-canvas text-[11px] tracking-wider text-ink-500 uppercase">
                    <tr>
                      <th scope="col" className="px-3 py-2 font-semibold">Row</th>
                      <th scope="col" className="px-3 py-2 font-semibold">File row</th>
                      <th scope="col" className="px-3 py-2 font-semibold">Status</th>
                      <th scope="col" className="px-3 py-2 font-semibold">Reason</th>
                      <th scope="col" className="px-3 py-2 font-semibold">Airline / route</th>
                    </tr>
                  </thead>
                  <tbody>
                    {problemRows.map((row) => (
                      <tr key={row.row_number} className="border-t border-line align-top">
                        <td className="px-3 py-2 font-mono text-[12px]">{row.row_number}</td>
                        <td className="px-3 py-2 font-mono text-[12px] text-ink-500">{row.source_row}</td>
                        <td className="px-3 py-2"><RowStatusBadge status={row.status} /></td>
                        <td className="px-3 py-2 text-ink-700">
                          <ul className="space-y-1">
                            {row.issues.map((issue) => (
                              <li key={`${issue.code}-${issue.field ?? 'row'}`}>
                                <span className="font-mono text-[11px] text-danger-600">{issue.code}</span>{' '}
                                {issue.message}
                              </li>
                            ))}
                          </ul>
                        </td>
                        <td className="px-3 py-2 text-ink-500">
                          {[row.inputs.airline, row.inputs.source_city, row.inputs.destination_city]
                            .filter(Boolean)
                            .join(' · ') || '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {job.issues_truncated ? (
                <p className="mt-2 text-xs text-ink-500">
                  Only the first rows are shown here; the downloaded CSV and the results export
                  contain the full set.
                </p>
              ) : null}
            </>
          )}
        </div>
      </Card>

      <Card>
        <CardHeader title="Run the model" description="Synchronous, bounded, and in file order." />
        <div className="card-pad space-y-3 pt-4">
          <p className="text-[13px] leading-relaxed text-ink-600">
            {formatNumber(predictRows)} rows will be predicted with the trained historical model.
            Each result keeps the row order and gets its own empirical interval. The request returns
            when the work is done; the server stops at its configured processing time limit and marks
            any remaining rows as failed rather than pretending they were predicted.
          </p>
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="secondary" onClick={onBack} icon={<ArrowLeft className="size-4" aria-hidden="true" />}>
              Back to preview
            </Button>
            <Button
              loading={busy}
              disabled={predictRows === 0}
              onClick={onRun}
              icon={<Play className="size-4" aria-hidden="true" />}
            >
              Run predictions
            </Button>
          </div>
        </div>
      </Card>
    </div>
  )
}
