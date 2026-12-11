import { Download, Infinity as InfinityIcon, UploadCloud } from 'lucide-react'
import { useRef, useState } from 'react'

import { ApiError } from '../../lib/api/client'
import { api } from '../../lib/api/endpoints'
import type { BatchUnlimitedResult } from '../../lib/api/types'
import { saveBlob } from '../../lib/download'
import { formatINR, formatNumber } from '../../lib/format'
import { Alert } from '../ui/Alert'
import { Button } from '../ui/Button'
import { Card, CardHeader } from '../ui/Card'

const MB = 1024 * 1024

function humanSize(bytes: number): string {
  if (bytes >= MB) return `${(bytes / MB).toFixed(bytes % MB === 0 ? 0 : 1)} MB`
  return `${Math.round(bytes / 1024)} KB`
}

function extensionOf(name: string): string {
  const index = name.lastIndexOf('.')
  return index === -1 ? '' : name.slice(index).toLowerCase()
}

/**
 * The no-limit path. The interactive upload keeps a file in memory and predicts row by row, so it
 * has to cap rows; this mode streams the CSV to disk and scores it in chunks instead, so neither the
 * file size nor the row count is capped. The trade-off is that it returns a summary and a results CSV
 * rather than the paginated preview.
 */
export function UnlimitedUpload() {
  const inputRef = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [result, setResult] = useState<BatchUnlimitedResult | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [localError, setLocalError] = useState<string | null>(null)

  const choose = (candidate: File | undefined) => {
    if (!candidate) return
    if (extensionOf(candidate.name) !== '.csv') {
      setLocalError('No-limit mode reads CSV files. Export the workbook as .csv and try again.')
      setFile(null)
      return
    }
    setLocalError(null)
    setError(null)
    setFile(candidate)
  }

  const upload = async () => {
    if (!file) return
    setBusy(true)
    setError(null)
    setResult(null)
    try {
      setResult(await api.batchUploadUnlimited(file))
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : null)
    } finally {
      setBusy(false)
    }
  }

  const download = async () => {
    if (!result) return
    setDownloading(true)
    setError(null)
    try {
      const stem = result.filename.replace(/\.[^.]+$/, '') || 'batch'
      saveBlob(await api.batchUnlimitedDownload(result.job_id), `${stem}_predictions.csv`)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : null)
    } finally {
      setDownloading(false)
    }
  }

  return (
    <Card>
      <CardHeader
        title="No-limit upload (whole file)"
        description="No size limit and no row limit. The file is read in chunks and every row is scored, then the full results CSV is available to download."
        icon={<InfinityIcon className="size-4.5" aria-hidden="true" />}
      />
      <div className="card-pad space-y-4 pt-5">
        <div className="rounded-2xl border border-dashed border-line-strong bg-canvas/60 px-5 py-6 text-center">
          <UploadCloud className="mx-auto size-6 text-brand-600" aria-hidden="true" />
          <p className="mt-2 text-sm font-medium text-ink-900">
            Choose a CSV of any size (lakhs or crores of rows)
          </p>
          <p className="mt-1 text-[13px] text-ink-500">
            CSV only. The file is streamed to a temporary folder, scored in chunks, and the results
            CSV is kept for two hours.
          </p>
          <div className="mt-3 flex justify-center">
            <Button variant="secondary" onClick={() => inputRef.current?.click()}>
              Choose CSV
            </Button>
          </div>
          <input
            ref={inputRef}
            type="file"
            accept=".csv"
            className="sr-only"
            aria-label="No-limit dataset file"
            onChange={(event) => choose(event.target.files?.[0])}
          />
          {file ? (
            <p className="mt-3 text-[13px] text-ink-700">
              <span className="font-medium">{file.name}</span> · {humanSize(file.size)}
            </p>
          ) : null}
        </div>

        {localError ? (
          <Alert tone="danger" title="That file cannot be used">
            {localError}
          </Alert>
        ) : null}

        {error ? (
          <Alert tone="danger" title="The request failed" live>
            <p>{error.message}</p>
            <p className="mt-1 font-mono text-[11px] text-ink-500">
              {error.code}
              {error.status ? ` · HTTP ${error.status}` : null}
            </p>
          </Alert>
        ) : null}

        <div className="flex flex-wrap items-center gap-2">
          <Button loading={busy} disabled={!file} onClick={upload}>
            Upload and score every row
          </Button>
          {busy ? (
            <span className="text-[13px] text-ink-500">
              Scoring the whole file — a large file can take a few minutes. Keep this tab open.
            </span>
          ) : null}
        </div>

        {result ? (
          <div className="space-y-3 rounded-xl border border-line bg-canvas/60 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-sm font-medium text-ink-900">
                {formatNumber(result.rows_total)} rows scored in {result.duration_seconds.toFixed(1)} s
              </p>
              <Button
                variant="secondary"
                loading={downloading}
                onClick={download}
                icon={<Download className="size-4" aria-hidden="true" />}
              >
                Download results CSV
              </Button>
            </div>
            <dl className="grid grid-cols-2 gap-3 text-[13px] sm:grid-cols-4">
              <div>
                <dt className="text-ink-500">Predicted</dt>
                <dd className="font-medium text-ink-900">{formatNumber(result.predicted_rows)}</dd>
              </div>
              <div>
                <dt className="text-ink-500">Invalid rows</dt>
                <dd className="font-medium text-ink-900">{formatNumber(result.invalid_rows)}</dd>
              </div>
              <div>
                <dt className="text-ink-500">Mean fare</dt>
                <dd className="font-medium text-ink-900">{formatINR(result.mean_fare)}</dd>
              </div>
              <div>
                <dt className="text-ink-500">Fare range</dt>
                <dd className="font-medium text-ink-900">
                  {formatINR(result.min_fare)} – {formatINR(result.max_fare)}
                </dd>
              </div>
            </dl>
            {Object.keys(result.error_counts).length > 0 ? (
              <p className="text-[12px] text-ink-500">
                Rejections:{' '}
                {Object.entries(result.error_counts)
                  .map(([code, count]) => `${code} (${formatNumber(count)})`)
                  .join(', ')}
              </p>
            ) : null}
            {result.file_warnings.map((warning) => (
              <p key={warning} className="text-[12px] text-ink-500">
                {warning}
              </p>
            ))}
            <p className="text-[12px] text-ink-500">{result.retention_note}</p>
          </div>
        ) : null}
      </div>
    </Card>
  )
}
