import { useState } from 'react'

import { ProgressStep } from '../components/batch/ProgressStep'
import { PreviewStep } from '../components/batch/PreviewStep'
import { ResultsStep } from '../components/batch/ResultsStep'
import { UnlimitedUpload } from '../components/batch/UnlimitedUpload'
import { UploadStep } from '../components/batch/UploadStep'
import { ValidationStep } from '../components/batch/ValidationStep'
import { Alert } from '../components/ui/Alert'
import { PageHeader } from '../components/ui/PageHeader'
import { useAsync } from '../hooks/useAsync'
import { ApiError } from '../lib/api/client'
import { api } from '../lib/api/endpoints'
import type { BatchUploadResponse } from '../lib/api/types'
import { saveBlob } from '../lib/download'
import { cn } from '../lib/cn'

type Step = 'upload' | 'preview' | 'validation' | 'progress' | 'results'

const STEPS: { key: Step; label: string }[] = [
  { key: 'upload', label: 'Upload' },
  { key: 'preview', label: 'Preview' },
  { key: 'validation', label: 'Validate' },
  { key: 'results', label: 'Results' },
]

function stepIndex(step: Step): number {
  if (step === 'progress') return 2
  return STEPS.findIndex((item) => item.key === step)
}

export default function BatchPredictionPage() {
  const limits = useAsync((signal) => api.batchLimits({ signal }), [])
  const [step, setStep] = useState<Step>('upload')
  const [job, setJob] = useState<BatchUploadResponse | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [uploading, setUploading] = useState(false)
  const [predicting, setPredicting] = useState(false)
  const [templateBusy, setTemplateBusy] = useState(false)
  const [downloadBusy, setDownloadBusy] = useState(false)
  const [remapping, setRemapping] = useState(false)

  const upload = async (file: File) => {
    setUploading(true)
    setError(null)
    try {
      const result = await api.batchUpload(file)
      setJob(result)
      setStep('preview')
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : null)
    } finally {
      setUploading(false)
    }
  }

  const applyMapping = async (mapping: Record<string, string>) => {
    if (!job) return
    setRemapping(true)
    setError(null)
    try {
      setJob(await api.batchValidate(job.job_id, mapping))
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : null)
    } finally {
      setRemapping(false)
    }
  }

  const downloadTemplate = async () => {
    setTemplateBusy(true)
    setError(null)
    try {
      saveBlob(await api.batchTemplate(), 'batch_prediction_template.csv')
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : null)
    } finally {
      setTemplateBusy(false)
    }
  }

  const downloadErrors = async () => {
    if (!job) return
    setDownloadBusy(true)
    setError(null)
    try {
      saveBlob(await api.batchDownload(job.job_id, 'errors'), 'invalid_rows.csv')
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : null)
    } finally {
      setDownloadBusy(false)
    }
  }

  const runPredictions = async () => {
    if (!job) return
    setError(null)
    setPredicting(true)
    setStep('progress')
    try {
      await api.batchPredict(job.job_id, {})
      setStep('results')
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : null)
      setStep('validation')
    } finally {
      setPredicting(false)
    }
  }

  const reset = () => {
    if (job) {
      // Best-effort cleanup; the job also expires on its own.
      void api.batchDelete(job.job_id).catch(() => undefined)
    }
    setJob(null)
    setError(null)
    setStep('upload')
  }

  const current = stepIndex(step)

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Dataset batch prediction"
        title="Batch Prediction / Upload Dataset"
        description="Upload a CSV or XLSX of itineraries, check every row, run the same trained model used for single predictions, and export the results. No uploaded data is written to disk or the database."
      />

      <ol className="flex flex-wrap items-center gap-2 text-[13px]" aria-label="Progress">
        {STEPS.map((item, index) => (
          <li key={item.key} className="flex items-center gap-2">
            <span
              className={cn(
                'grid size-6 place-items-center rounded-full text-[11px] font-semibold',
                index < current
                  ? 'bg-success-50 text-success-600 ring-1 ring-success-600/20'
                  : index === current
                    ? 'bg-brand-600 text-white'
                    : 'bg-canvas text-ink-400 ring-1 ring-line',
              )}
              aria-hidden="true"
            >
              {index + 1}
            </span>
            <span className={index === current ? 'font-semibold text-ink-900' : 'text-ink-500'}>
              {item.label}
            </span>
            {index < STEPS.length - 1 ? <span className="mx-1 text-ink-300">→</span> : null}
          </li>
        ))}
      </ol>

      {error ? (
        <Alert tone="danger" title="The request failed" live>
          <p>{error.message}</p>
          <p className="mt-1 font-mono text-[11px] text-ink-500">
            {error.code}
            {error.status ? ` · HTTP ${error.status}` : null}
          </p>
        </Alert>
      ) : null}

      {limits.error ? (
        <Alert tone="warn" title="Upload limits could not be loaded">
          {limits.error.message} The server still enforces them when a file is uploaded.
        </Alert>
      ) : null}

      {step === 'upload' ? (
        <div className="space-y-5">
          <UploadStep
            limits={limits.data}
            loadingLimits={limits.loading}
            busy={uploading}
            onUpload={upload}
            onDownloadTemplate={downloadTemplate}
            templateBusy={templateBusy}
          />
          <UnlimitedUpload />
        </div>
      ) : null}

      {step === 'preview' && job ? (
        <PreviewStep
          job={job}
          onBack={reset}
          onContinue={() => setStep('validation')}
          onApplyMapping={applyMapping}
          remapping={remapping}
        />
      ) : null}

      {step === 'validation' && job ? (
        <ValidationStep
          job={job}
          busy={predicting}
          onBack={() => setStep('preview')}
          onRun={runPredictions}
          onDownloadErrors={downloadErrors}
          downloadBusy={downloadBusy}
        />
      ) : null}

      {step === 'progress' && job ? (
        <ProgressStep
          rows={job.validation.valid_rows + job.validation.warning_rows}
          maxSeconds={job.limits.max_processing_seconds}
        />
      ) : null}

      {step === 'results' && job ? (
        <ResultsStep jobId={job.job_id} filename={job.filename} onReset={reset} />
      ) : null}
    </div>
  )
}
