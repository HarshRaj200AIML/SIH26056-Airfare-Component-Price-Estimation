/**
 * Typed mirror of the Phase 4 OpenAPI schemas (`docs/phase5/openapi.json`, captured 2026-11-15).
 * Field names and nullability match the backend's Pydantic models exactly.
 */

export interface ApiErrorBody {
  success: false
  error: {
    code: string
    message: string
    details?: Record<string, unknown>
  }
  status?: string
  request_id?: string
}

export interface PredictionRequestInput {
  airline: string
  source_city: string
  destination_city: string
  duration: number
  stops: string
  days_left: number
  cabin: string
  departure_slot?: string
  arrival_slot?: string
}

export interface ExplanationRequestInput extends PredictionRequestInput {
  top_k?: number
}

export type RiskPreference = 'low' | 'medium' | 'high'
export type AdviceDecision = 'book' | 'wait' | 'insufficient_evidence'
export type AdviceConfidence = 'low' | 'medium' | 'high' | 'unknown'

export interface AdviceRequestInput extends PredictionRequestInput {
  /** Omit to receive the estimate and interval with decision = insufficient_evidence. */
  quoted_fare?: number
  max_budget?: number
  risk_preference?: RiskPreference
}

export interface QuoteComparison {
  quoted_fare: number
  delta_inr: number
  delta_pct: number
  position: 'below' | 'inside' | 'above'
  within_interval: boolean
  lower_bound: number | null
  upper_bound: number | null
}

export interface SavingsRange {
  low_inr: number
  high_inr: number
  note: string
}

export interface BudgetCheck {
  max_budget: number | null
  within_budget: boolean | null
  headroom_inr: number | null
}

export interface AdviceProvenance {
  source: 'model_estimate'
  observed: boolean
  model_version: string
  confidence: AdviceConfidence
  generated_at: string
  limitations: string[]
}

export interface AdviceResponse {
  success: boolean
  request_id: string
  generated_at: string
  decision: AdviceDecision
  reason_code: string
  confidence: AdviceConfidence
  prediction: FareEstimate
  model: ModelRef
  quote_comparison: QuoteComparison | null
  potential_savings: SavingsRange | null
  budget: BudgetCheck
  rationale: string
  key_factors: string[]
  limitations: string[]
  provenance: AdviceProvenance
  persisted: boolean
  scenario_id: string | null
  recommendation_id: number | null
  created_at: string
}

export interface FareEstimate {
  estimated_fare: number
  currency: 'INR'
  lower_bound: number | null
  upper_bound: number | null
  interval_nominal_coverage: number | null
  interval_empirical_coverage_pct: number | null
  interval_method: string
  interval_note: string
}

export interface ModelRef {
  name: string
  version: string
  family: string
  algorithm: string | null
}

export interface PredictionResponse {
  success: boolean
  request_id: string
  prediction: FareEstimate
  model: ModelRef
  resolved_inputs: Record<string, unknown> & {
    airline?: string
    cabin?: string
    source_city?: string
    destination_city?: string
    duration?: number
    stops?: number
    days_left?: number
    departure_slot?: string
    arrival_slot?: string
  }
  warnings: string[]
  disclaimer: string
  persisted: boolean
  created_at: string
  message: string
}

export type ContributionDirection = 'increases_fare' | 'decreases_fare'

export interface FeatureContribution {
  feature: string
  label: string
  contribution_inr: number
  direction: ContributionDirection
  impact_share_pct: number
  input_value: string | null
}

export interface ExplanationResponse {
  success: boolean
  request_id: string
  prediction: FareEstimate
  model: ModelRef
  baseline_fare: number
  contributions: FeatureContribution[]
  positive_total_inr: number
  negative_total_inr: number
  methodology: string
  caveat: string
  explanation_cached: boolean
  created_at: string
}

export interface AirlinesResponse {
  count: number
  airlines: string[]
}

export interface RouteItem {
  route_id: string
  source_city: string
  destination_city: string
}

export interface RoutesResponse {
  count: number
  routes: RouteItem[]
}

export interface CabinItem {
  cabin: string
  interval_half_width_inr: number | null
  measured_coverage_pct: number | null
}

export interface CabinsResponse {
  count: number
  cabins: CabinItem[]
}

export interface StopsResponse {
  count: number
  stops: string[]
  note: string
}

export interface MetricBlock {
  n: number | null
  mae: number | null
  rmse: number | null
  r2: number | null
  mdape_pct: number | null
  p90_abs_error: number | null
  bias_mean_error: number | null
}

export interface DatasetInfo {
  name: string
  rows: number
  features: number
  airlines: number
  routes: number
  booking_window: string
  cabins: string
  source_note: string
}

export interface CabinCoverage {
  n: number
  half_width_inr: number
  coverage_pct: number
  global_width_coverage_pct: number
  mean_width_inr: number
}

export interface IntervalInfo {
  method: string
  nominal_coverage: number | null
  empirical_coverage_pct: number | null
  half_width_by_cabin: Record<string, number>
  coverage_by_cabin: Record<string, CabinCoverage>
  caveat: string
}

export interface ModelInfoResponse {
  name: string
  version: string
  family: string
  target: string
  selection_rule: string
  dataset: DatasetInfo
  numeric_features: string[]
  categorical_features: string[]
  metrics: Record<string, MetricBlock>
  interval: IntervalInfo
  limitations: string[]
  known_weaknesses: string[]
  compatible: boolean
  warnings: string[]
}

export interface PredictionRecord {
  id: number
  request_id: string
  airline: string
  source_city: string
  destination_city: string
  duration_hours: number
  stops: number
  days_left: number
  cabin: string
  predicted_fare: number
  lower_bound: number | null
  upper_bound: number | null
  model_version: string
  latency_ms: number | null
  created_at: string
}

export interface PaginatedPredictions {
  total: number
  limit: number
  offset: number
  items: PredictionRecord[]
}

export interface HealthResponse {
  status: 'ok' | 'degraded'
  service: string
  version: string
  environment: string
  uptime_seconds: number
  model: {
    status?: string
    loaded?: boolean
    load_seconds?: number
    version_match?: boolean
    version?: string | null
    name?: string | null
    conformal_intervals?: boolean
    error?: string
  }
  database: {
    status?: string
    dialect?: string
    latency_ms?: number
    required?: boolean
    error?: string
  }
}

export interface ReadinessResponse {
  ready: boolean
  checks: Record<string, unknown>
  message: string
}
