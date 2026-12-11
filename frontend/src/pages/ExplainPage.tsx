import { BrainCircuit, Info, RefreshCw, ShieldCheck } from 'lucide-react'
import { Link } from 'react-router-dom'

import { ContributionChart } from '../components/explain/ContributionChart'
import { ContributionTable } from '../components/explain/ContributionTable'
import { ExplanationAssistant } from '../components/explain/ExplanationAssistant'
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

/** Required Phase 19 wording; rendered verbatim and never paraphrased in the UI. */
const EXPLANATION_DISCLAIMER =
  'These explanations describe how the trained model produced its estimate. They do not establish causal airline pricing decisions and do not represent live ticket prices.'

export default function ExplainPage() {
  const { request, result } = usePredictionStore()

  const explanation = useAsync(
    (signal) => {
      if (!request) return Promise.reject(new Error('missing request'))
      return api.explainPrediction({ ...request, top_k: TOP_K }, { signal })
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
  const shownTotal =
    data?.contributions.reduce((sum, item) => sum + item.contribution_inr, 0) ?? 0
  const intervalPct =
    data?.prediction.interval_nominal_coverage != null
      ? Math.round(data.prediction.interval_nominal_coverage * 100)
      : null

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Step 3 of 3"
        title="Why this estimate?"
        description="Reconciled SHAP attributions from the same trained RandomForestRegressor and the same preprocessing that produced the estimate. Contributions are additive in rupees; they explain this model's output for this row, not an airline's pricing decision."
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
          <span className="sr-only">Loading the reconciled SHAP explanation from the API…</span>
        </div>
      ) : null}

      {data && !explanation.loading ? (
        <PageGrid>
          <div className="space-y-5">
            <Card>
              <CardHeader
                title="From baseline to estimate"
                description="The baseline is the model output before this row's feature effects. The omitted remainder covers features outside the displayed top list."
                icon={<BrainCircuit className="size-4.5" aria-hidden="true" />}
                actions={
                  data.explanation_cached ? (
                    <Badge tone="neutral">cached</Badge>
                  ) : (
                    <Badge tone="brand">fresh</Badge>
                  )
                }
              />
              <div className="card-pad pt-5">
                <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                  <SumBlock
                    label="Model estimate"
                    value={formatINRPrecise(data.prediction.estimated_fare)}
                    tone="strong"
                  />
                  <SumBlock
                    label={intervalPct != null ? `${intervalPct}% empirical interval` : 'Empirical interval'}
                    value={`${formatINRPrecise(data.prediction.lower_bound)} – ${formatINRPrecise(
                      data.prediction.upper_bound,
                    )}`}
                    tone="neutral"
                  />
                  <SumBlock label="Baseline fare" value={formatINRPrecise(data.baseline_fare)} tone="neutral" />
                  <SumBlock
                    label="Net feature effect"
                    value={formatSignedINR(data.net_feature_effect_inr)}
                    tone="brand"
                  />
                </div>

                <div className="mt-4 rounded-xl border border-line bg-canvas px-3.5 py-3">
                  <p className="text-[10px] font-semibold tracking-wider text-ink-500 uppercase">
                    Additivity check
                  </p>
                  <p className="tnum mt-1.5 font-mono text-[11px] leading-relaxed text-ink-700">
                    {formatINRPrecise(data.baseline_fare)} +{' '}
                    {formatSignedINRPrecise(shownTotal)} +{' '}
                    {formatSignedINRPrecise(data.other_contributions_inr)} ={' '}
                    {formatINRPrecise(data.reconciliation.reconstructed_fare)}
                  </p>
                  <p
                    className={
                      data.reconciliation.within_tolerance
                        ? 'mt-1.5 text-[12px] font-medium text-success-600'
                        : 'mt-1.5 text-[12px] font-medium text-danger-600'
                    }
                  >
                    {data.reconciliation.within_tolerance
                      ? '✓ matches the estimate'
                      : 'does not reconcile within tolerance — treat this explanation as unavailable'}{' '}
                    <span className="font-normal text-ink-500">
                      (difference {formatSignedINRPrecise(data.reconciliation.difference_inr)}; tolerance ₹
                      {data.reconciliation.tolerance_inr.toFixed(2)})
                    </span>
                  </p>
                  <p className="mt-1.5 text-[11px] leading-relaxed text-ink-500">
                    {data.reconciliation.detail}
                  </p>
                </div>

                {data.warnings.length > 0 ? (
                  <ul className="mt-3 list-disc space-y-1 pl-5 text-[12px] text-ink-500">
                    {data.warnings.map((warning) => (
                      <li key={warning}>{warning}</li>
                    ))}
                  </ul>
                ) : null}
              </div>
            </Card>

            <Card>
              <CardHeader
                title="In plain language"
                description="Deterministic template prose generated by the backend from the same SHAP values. No language model was used and no fact is added."
                icon={<ShieldCheck className="size-4.5" aria-hidden="true" />}
              />
              <div className="card-pad space-y-3 pt-4 text-[13px] leading-relaxed text-ink-700">
                <p className="text-sm font-medium text-ink-900">{data.human.summary}</p>
                <p>{data.human.baseline_sentence}</p>
                <ul className="list-disc space-y-1.5 pl-5">
                  {data.human.bullets.map((bullet) => (
                    <li key={bullet}>{bullet}</li>
                  ))}
                </ul>
                <p className="font-medium text-ink-900">{data.human.strongest_influence}</p>
                <p>{data.human.interpretation}</p>
                <p className="text-[11px] text-ink-400">
                  Generated by: {data.human.generated_by} · language: {data.human.language}
                </p>
              </div>
            </Card>

            <Card>
              <CardHeader
                title="Feature contributions"
                description={`Top ${data.contributions.length} of ${data.feature_count_evaluated} source features by absolute effect, in Indian rupees. ${data.contributions_omitted} feature(s) are summarised in the omitted remainder of ${formatSignedINRPrecise(
                  data.other_contributions_inr,
                )}.`}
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
              <p className="mt-2 text-[13px] leading-relaxed text-ink-500">{data.method_detail}</p>
              <p className="mt-2 text-[12px] leading-relaxed text-ink-500">{data.methodology}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <Badge tone="brand">{data.model.name}</Badge>
                <Badge tone="neutral">{data.model.version}</Badge>
                <Badge tone="neutral">{data.method}</Badge>
                {data.shap_version ? <Badge tone="neutral">shap {data.shap_version}</Badge> : null}
              </div>
              <p className="mt-3 text-[11px] text-ink-400">
                {data.feature_count_evaluated} source features aggregated from{' '}
                {data.transformed_feature_count} transformed columns.
              </p>
            </Card>

            <Alert tone="info" title="What these explanations are">
              {EXPLANATION_DISCLAIMER}
            </Alert>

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
                <li>
                  The model has no departure date or booking timestamp, so weekday, month, season and
                  holiday effects are not modelled.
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

      {data && !explanation.loading ? (
        <Card className="card-pad">
          <ExplanationAssistant request={request} />
        </Card>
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
