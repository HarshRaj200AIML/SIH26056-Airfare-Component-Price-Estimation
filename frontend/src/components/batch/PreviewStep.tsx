import { ArrowLeft, ArrowRight, Columns3, FileSpreadsheet, Save } from 'lucide-react'
import { useEffect, useState } from 'react'

import type { BatchUploadResponse } from '../../lib/api/types'
import { formatDateTime } from '../../lib/format'
import { Alert } from '../ui/Alert'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'
import { Card, CardHeader } from '../ui/Card'

interface PreviewStepProps {
  job: BatchUploadResponse
  onBack: () => void
  onContinue: () => void
  onApplyMapping: (mapping: Record<string, string>) => Promise<void>
  remapping: boolean
}

export function PreviewStep({
  job,
  onBack,
  onContinue,
  onApplyMapping,
  remapping,
}: PreviewStepProps) {
  const ignored = job.mapping.ignored_columns
  const [drafts, setDrafts] = useState<Record<string, string>>({})

  useEffect(() => {
    setDrafts(
      Object.fromEntries(
        job.mapping_entries.map((entry) => [entry.input_field, entry.column ?? '']),
      ),
    )
  }, [job])

  const changed = job.mapping_entries.some(
    (entry) => (drafts[entry.input_field] ?? '') !== (entry.column ?? ''),
  )

  const apply = () => {
    const mapping = Object.fromEntries(
      Object.entries(drafts).filter(([, column]) => column !== ''),
    )
    void onApplyMapping(mapping)
  }

  return (
    <div className="space-y-5">
      <Card>
        <CardHeader
          title="Parsed dataset"
          description={`${job.filename} · ${job.file_format.toUpperCase()} · uploaded ${formatDateTime(job.uploaded_at)}${job.sheet_name ? ` · sheet “${job.sheet_name}”` : ''}`}
          icon={<FileSpreadsheet className="size-4.5" aria-hidden="true" />}
          actions={<Badge tone="brand">{job.validation.total_rows} data rows</Badge>}
        />

        <div className="card-pad space-y-5 pt-5">
          {job.file_warnings.length ? (
            <Alert tone="warn" title="File-level notes">
              <ul className="list-disc space-y-1 pl-4">
                {job.file_warnings.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
            </Alert>
          ) : null}

          {job.mapping.missing.length ? (
            <Alert tone="danger" title="Required model inputs are missing">
              {job.mapping.missing.join(', ')} could not be found in this file, so every row will be
              reported invalid until that changes. Rename the column or upload a file that has it.
            </Alert>
          ) : null}

          <div className="overflow-x-auto rounded-xl border border-line">
            <table className="w-full min-w-[640px] text-left text-[13px]">
              <caption className="sr-only">
                First {job.preview.length} rows exactly as they were parsed
              </caption>
              <thead className="bg-canvas text-[11px] tracking-wider text-ink-500 uppercase">
                <tr>
                  {job.columns.map((column) => (
                    <th key={column} scope="col" className="px-3 py-2 font-semibold whitespace-nowrap">
                      {column}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {job.preview.map((row, index) => (
                  <tr key={index} className="border-t border-line">
                    {job.columns.map((column) => (
                      <td key={column} className="px-3 py-2 text-ink-700">
                        {row[column] === '' ? <span className="text-ink-400">—</span> : row[column]}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-xs text-ink-500">
            Showing {job.preview.length} of {job.validation.total_rows} rows
            {job.preview_truncated ? ' (preview truncated)' : ''}. Row values are shown verbatim; the
            model input is built per row during validation.
          </p>
        </div>
      </Card>

      <Card>
        <CardHeader
          title="Column mapping"
          description="Canonical names and documented aliases only. Nothing is guessed into a model feature."
          icon={<Columns3 className="size-4.5" aria-hidden="true" />}
        />
        <div className="card-pad pt-5">
          <div className="overflow-x-auto rounded-xl border border-line">
            <table className="w-full min-w-[560px] text-left text-[13px]">
              <thead className="bg-canvas text-[11px] tracking-wider text-ink-500 uppercase">
                <tr>
                  <th scope="col" className="px-3 py-2 font-semibold">Model input</th>
                  <th scope="col" className="px-3 py-2 font-semibold">Column in file</th>
                  <th scope="col" className="px-3 py-2 font-semibold">Status</th>
                  <th scope="col" className="px-3 py-2 font-semibold">Note</th>
                </tr>
              </thead>
              <tbody>
                {job.mapping_entries.map((entry) => (
                  <tr key={entry.input_field} className="border-t border-line">
                    <td className="px-3 py-2 font-mono text-[12px] text-ink-900">
                      {entry.input_field}
                      {entry.required ? <span className="text-danger-600"> *</span> : null}
                    </td>
                    <td className="px-3 py-2 text-ink-700">
                      {entry.column ?? <span className="text-ink-400">not found</span>}
                    </td>
                    <td className="px-3 py-2">
                      {entry.matched ? (
                        <Badge tone="success">matched</Badge>
                      ) : entry.required ? (
                        <Badge tone="danger">missing</Badge>
                      ) : (
                        <Badge tone="neutral">optional</Badge>
                      )}
                    </td>
                    <td className="px-3 py-2 text-ink-500">{entry.note ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="mt-4 rounded-xl border border-line bg-canvas/60 p-4">
            <p className="text-[13px] font-semibold text-ink-900">Correct the mapping</p>
            <p className="mt-1 text-[12px] leading-relaxed text-ink-500">
              Pick a different column when the detected name is not the right one. Leaving an input
              unmapped is only allowed for the optional time slots.
            </p>
            <div className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {job.mapping_entries.map((entry) => (
                <label
                  key={entry.input_field}
                  className="text-[11px] font-semibold tracking-wide text-ink-500 uppercase"
                >
                  {entry.input_field}
                  {entry.required ? <span className="text-danger-600"> *</span> : null}
                  <select
                    aria-label={`Map ${entry.input_field}`}
                    className="input mt-1 w-full normal-case"
                    value={drafts[entry.input_field] ?? ''}
                    onChange={(event) =>
                      setDrafts((current) => ({
                        ...current,
                        [entry.input_field]: event.target.value,
                      }))
                    }
                  >
                    <option value="">Not mapped</option>
                    {job.columns.map((column) => (
                      <option key={column} value={column}>
                        {column}
                      </option>
                    ))}
                  </select>
                </label>
              ))}
            </div>
            <div className="mt-3">
              <Button
                size="sm"
                variant="secondary"
                loading={remapping}
                disabled={!changed}
                onClick={apply}
                icon={<Save className="size-3.5" aria-hidden="true" />}
              >
                Apply mapping
              </Button>
            </div>
          </div>

          {ignored.length ? (
            <Alert tone="info" title="Observed fare column kept aside" className="mt-4">
              {ignored.join(', ')} holds a fare. It is <strong>not</strong> a model input and was not
              used to produce any estimate.
            </Alert>
          ) : null}

          {job.mapping.warnings.length ? (
            <ul className="mt-3 list-disc space-y-1 pl-5 text-[13px] text-ink-600">
              {job.mapping.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          ) : null}
        </div>
      </Card>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <Button variant="secondary" onClick={onBack} icon={<ArrowLeft className="size-4" aria-hidden="true" />}>
          Choose another file
        </Button>
        <Button onClick={onContinue} icon={<ArrowRight className="size-4" aria-hidden="true" />}>
          Continue to validation
        </Button>
      </div>
    </div>
  )
}
