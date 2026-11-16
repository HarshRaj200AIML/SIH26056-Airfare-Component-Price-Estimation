import { BrainCircuit, Info, RefreshCw } from 'lucide-react'
import { Link } from 'react-router-dom'

import { ContributionChart } from '../components/explain/ContributionChart'
import { ContributionTable } from '../components/explain/ContributionTable'
import { Alert } from '../components/ui/Alert'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card, CardHeader } from '../components/ui/Card'
import { EmptyState, ErrorState, Skeleton } from '../components/ui/Feedback'
import { PageGrid, PageHeader } from '../components/ui/PageHeader'
import { usePredictionStore } from '../context/PredictionContext'
import { useAsync } from '../hooks/useAsync'
import { api } from '../lib/api/endpoints'
import { formatINRPrecise, formatSignedINR, formatSignedINRPrecise } from '../lib/format'

const TOP_K = 12

export default function ExplainPage() {
  const { request, result } = usePredictionStore()

  const explanation = useAsync(
    (signal) => {
      if (!request) return Promise.reject(new Error('missing request'))
      return api.explain({ ...request, top_k: TOP_K }, { signal })
    },
    [request],
    { enabled: request !== null },
  )

  if (!request) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="Step 3 of 3" title="Explainable AI" />
        <EmptyState
          title="Nothing to explain yet"
          description="Explanations are computed for the most recent request in this session. Generate an estimate first — SHAP values are always requested from the API, never calculated in the browser."
          icon={<BrainCircuit className="size-5" aria-hidden="true" />}
          action={
            <Link to="/predict" className="btn-primary mt-1">
              Estimate a fare
            </Link>
          }
        />
      </div>
    )
  }

  const data = explanation.data
  const additivity = data
    ? data.baseline_fare + data.positive_total_inr + data.negative_total_inr
    : 0

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Step 3 of 3"
        title="Why this estimate?"
        description="SHAP attributions returned by /api/v1/predict/explain for the same inputs. Contributions are additive in rupees and explain the model's reasoning — not causal effects."
        actions={
          <Button
            variant="secondary"
            onClick={explanation.reload}
            loading={explanation.loading}
            icon={<RefreshCw className="size-4" aria-hidden="true" />}
          >
            Recompute
          </Button>
        }
      />

      {explanation.error ? (
        <ErrorState error={explanation.error} onRetry={explanation.reload} />
      ) : null}

      {explanation.loading ? (
        <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_340px]" aria-busy="true" aria-live="polite">
          <Skeleton className="h-[520px]" />
          <div className="space-y-4">
            <Skeleton className="h-40" />
            <Skeleton className="h-56" />
          </div>
          <span className="sr-only">Loading SHAP attributions from the API…</span>
        </div>
      ) : null}

      {data && !explanation.loading ? (
        <PageGrid>
          <div className="space-y-5">
            <Card>
              <CardHeader
                title="From baseline to estimate"
                description={`Baseline is the model output before this row's feature effects. Sum of positives ${formatSignedINR(
                  data.positive_total_inr,
                )}, negatives ${formatSignedINR(data.negative_total_inr)}.`}
                icon={<BrainCircuit className="size-4.5" aria-hidden="true" />}
                actions={
                  data.explanation_cached ? <Badge tone="neutral">cached</Badge> : <Badge tone="brand">fresh</Badge>
                }
              />
              <div className="card-pad pt-5">
                <div className="grid gap-4 sm:grid-cols-3">
                  <SumBlock label="Baseline fare" value={formatINRPrecise(data.baseline_fare)} tone="neutral" />
                  <SumBlock
                    label="Net feature effect"
                    value={formatSignedINR(data.positive_total_inr + data.negative_total_inr)}
                    tone="brand"
                  />
                  <SumBlock
                    label="Final estimate"
                    value={formatINRPrecise(data.prediction.estimated_fare)}
                    tone="strong"
                  />
                </div>
                <p className="tnum mt-4 rounded-lg bg-canvas px-3.5 py-2.5 font-mono text-[11px] leading-relaxed text-ink-500">
                  {formatINRPrecise(data.baseline_fare)} +{' '}
                  {formatSignedINRPrecise(data.positive_total_inr)}{' '}
                  {formatSignedINRPrecise(data.negative_total_inr)} ={' '}
                  {formatINRPrecise(additivity)}
                  {Math.abs(additivity - data.prediction.estimated_fare) < 0.02
                    ? ' ✓ matches the estimate'
                    : ' (rounding difference)'}
                </p>
              </div>
            </Card>

            <Card>
              <CardHeader
                title="Feature contributions"
                description={`Top ${data.contributions.length} features by absolute effect, in Indian rupees.`}
              />
              <div className="card-pad pt-4">
                <div className="mb-3 flex flex-wrap items-center gap-4 text-[11px] font-medium text-ink-500">
                  <span className="inline-flex items-center gap-1.5">
                    <span className="size-2.5 rounded-sm bg-[#b42318]" aria-hidden="true" /> Raises the fare
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="size-2.5 rounded-sm bg-[#0f7b57]" aria-hidden="true" /> Lowers the fare
                  </span>
                </div>
                <ContributionChart contributions={data.contributions} />
              </div>
              <div className="border-t border-line px-5 pb-5 sm:px-6">
                <ContributionTable contributions={data.contributions} />
              </div>
            </Card>
          </div>

          <aside className="space-y-4">
            <Card className="card-pad">
              <h2 className="text-sm font-semibold text-ink-900">Explanation methodology</h2>
              <p className="mt-2 text-[13px] leading-relaxed text-ink-500">{data.methodology}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <Badge tone="brand">{data.model.name}</Badge>
                <Badge tone="neutral">{data.model.version}</Badge>
              </div>
            </Card>

            <Alert tone="warn" title="Not causal">
              {data.caveat}
            </Alert>

            <Card className="card-pad">
              <h2 className="flex items-center gap-2 text-sm font-semibold text-ink-900">
                <Info className="size-4 text-brand-600" aria-hidden="true" />
                Reading the values
              </h2>
              <ul className="mt-2 space-y-2 text-[13px] leading-relaxed text-ink-500">
                <li>
                  A positive value is rupees added to the baseline for this input; a negative value is
                  rupees removed.
                </li>
                <li>
                  “Derived” features (non-stop flag, low-cost flag, duration per stop) are computed by
                  the backend from the submitted fields.
                </li>
                <li>
                  Impact share is the feature's absolute contribution as a percentage of all absolute
                  contributions.
                </li>
              </ul>
            </Card>

            {result ? (
              <Card className="card-pad">
                <h2 className="text-sm font-semibold text-ink-900">Same prediction</h2>
                <p className="mt-1 text-[13px] text-ink-500">
                  The estimate in this explanation matches the results page.
                </p>
                <Link to="/results" className="btn-secondary mt-3 w-full">
                  Back to results
                </Link>
              </Card>
            ) : null}
          </aside>
        </PageGrid>
      ) : null}
    </div>
  )
}

function SumBlock({
  label,
  value,
  tone,
}: {
  label: string
  value: string
  tone: 'neutral' | 'brand' | 'strong'
}) {
  return (
    <div className="rounded-xl border border-line bg-surface p-3.5">
      <p className="text-[10px] font-semibold tracking-wider text-ink-500 uppercase">{label}</p>
      <p
        className={
          tone === 'strong'
            ? 'tnum mt-1 text-lg font-semibold text-brand-700'
            : tone === 'brand'
              ? 'tnum mt-1 text-lg font-semibold text-ink-900'
              : 'tnum mt-1 text-lg font-medium text-ink-700'
        }
      >
        {value}
      </p>
    </div>
  )
}
