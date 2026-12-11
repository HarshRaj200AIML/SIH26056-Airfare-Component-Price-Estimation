import { Download, FileSpreadsheet, ShieldCheck, UploadCloud } from 'lucide-react'
import { useRef, useState } from 'react'

import type { BatchLimits } from '../../lib/api/types'
import { cn } from '../../lib/cn'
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

interface UploadStepProps {
  limits: BatchLimits | null
  loadingLimits: boolean
  busy: boolean
  onUpload: (file: File) => void
  onDownloadTemplate: () => void
  templateBusy: boolean
}

export function UploadStep({
  limits,
  loadingLimits,
  busy,
  onUpload,
  onDownloadTemplate,
  templateBusy,
}: UploadStepProps) {
  const [file, setFile] = useState<File | null>(null)
  const [localError, setLocalError] = useState<string | null>(null)
  const [dragging, setDragging] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)

  const choose = (candidate: File | undefined) => {
    if (!candidate) return
    const extension = extensionOf(candidate.name)
    if (extension !== '.csv' && extension !== '.xlsx') {
      setLocalError('Only .csv and .xlsx files are accepted. Save the workbook as .xlsx first.')
      setFile(null)
      return
    }
    if (limits && candidate.size > limits.max_upload_bytes) {
      setLocalError(
        `That file is ${humanSize(candidate.size)}; the interactive limit is ${humanSize(limits.max_upload_bytes)}. Use the no-limit upload below for a larger file.`,
      )
      setFile(null)
      return
    }
    setLocalError(null)
    setFile(candidate)
  }

  return (
    <div className="grid min-w-0 gap-5 lg:grid-cols-[minmax(0,1fr)_340px] lg:items-start [&>*]:min-w-0">
      <Card>
        <CardHeader
          title="Upload a dataset"
          description="One row per itinerary. Columns are matched to the model's own inputs — a fare column in the file is never fed to the model."
          icon={<UploadCloud className="size-4.5" aria-hidden="true" />}
        />

        <div className="card-pad space-y-4 pt-5">
          <div
            onDragOver={(event) => {
              event.preventDefault()
              setDragging(true)
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(event) => {
              event.preventDefault()
              setDragging(false)
              choose(event.dataTransfer.files?.[0])
            }}
            className={cn(
              'rounded-2xl border border-dashed px-5 py-9 text-center transition-colors',
              dragging ? 'border-brand-400 bg-brand-50' : 'border-line-strong bg-canvas/60',
            )}
          >
            <FileSpreadsheet className="mx-auto size-7 text-brand-600" aria-hidden="true" />
            <p className="mt-3 text-sm font-medium text-ink-900">
              Drag a CSV or XLSX file here, or choose one
            </p>
            <p className="mt-1 text-[13px] text-ink-500">
              {limits
                ? `Up to ${humanSize(limits.max_upload_bytes)}, ${limits.max_rows} data rows and ${limits.max_columns} columns.`
                : loadingLimits
                  ? 'Loading the configured limits…'
                  : 'Limits could not be loaded; the server will still enforce them.'}
            </p>
            <div className="mt-4 flex justify-center">
              <Button variant="secondary" onClick={() => inputRef.current?.click()}>
                Choose file
              </Button>
            </div>
            <input
              ref={inputRef}
              id="batch-dataset-file"
              type="file"
              accept=".csv,.xlsx"
              className="sr-only"
              aria-label="Dataset file"
              onChange={(event) => choose(event.target.files?.[0])}
            />
            {file ? (
              <p className="mt-4 text-[13px] text-ink-700">
                <span className="font-medium">{file.name}</span> · {humanSize(file.size)}
              </p>
            ) : null}
          </div>

          {localError ? (
            <Alert tone="danger" title="That file cannot be used">
              {localError}
            </Alert>
          ) : null}

          <div className="flex flex-wrap items-center gap-2">
            <Button loading={busy} disabled={!file} onClick={() => file && onUpload(file)}>
              Upload and validate
            </Button>
            <Button
              variant="ghost"
              loading={templateBusy}
              onClick={onDownloadTemplate}
              icon={<Download className="size-4" aria-hidden="true" />}
            >
              Download template
            </Button>
          </div>
        </div>
      </Card>

      <div className="space-y-5">
        <Card>
          <CardHeader title="What happens next" level={3} />
          <ol className="card-pad space-y-3 pt-4 text-[13px] leading-relaxed text-ink-600">
            <li>1. The file is parsed in memory and checked against the configured limits.</li>
            <li>2. Columns are mapped to the model inputs; you can correct the mapping.</li>
            <li>3. Every row is validated with the same rules as a live prediction request.</li>
            <li>4. Valid rows are predicted by the trained model, then you can export CSV or XLSX.</li>
          </ol>
        </Card>

        <Card>
          <CardHeader
            title="Privacy and retention"
            level={3}
            icon={<ShieldCheck className="size-4" aria-hidden="true" />}
          />
          <p className="card-pad pt-4 text-[13px] leading-relaxed text-ink-500">
            The file is never written to disk or to the database. It stays in the API process for a
            limited time (and disappears on restart), and uploaded values are never logged.
          </p>
        </Card>
      </div>
    </div>
  )
}
