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

export type CalendarConfidence = 'low' | 'medium' | 'high' | 'unknown'
export type CalendarWindowLabel = 'lowest' | 'highest' | 'typical' | 'only'

/** Everything `/predict` takes, except the scalar `days_left`, which becomes a list. */
export interface FareCalendarRequestInput
  extends Omit<PredictionRequestInput, 'days_left'> {
  /** Booking windows to compare (1–49, unique, at most 31). Omit for the backend default set. */
  days_left?: number[]
}

export interface CalendarWindow {
  days_left: number
  estimated_fare: number
  lower_bound: number | null
  upper_bound: number | null
  interval_nominal_coverage: number | null
  interval_empirical_coverage_pct: number | null
  confidence: CalendarConfidence
  rank: number
  label: CalendarWindowLabel
  is_lowest: boolean
  is_highest: boolean
  difference_from_lowest_inr: number
  difference_from_lowest_pct: number | null
  overlaps_lowest_interval: boolean
}

export interface CalendarSummary {
  lowest: CalendarWindow | null
  highest: CalendarWindow | null
  windows_compared: number
  span_inr: number | null
  span_pct: number | null
  meaningful_difference: boolean
  indistinguishable_from_lowest: number[]
  ranking_method: string
  comparison_note: string
}

export interface CalendarProvenance {
  source: 'model_estimate'
  observed: false
  model_version: string
  confidence: CalendarConfidence
  generated_at: string
  limitations: string[]
}

export interface FareCalendarResponse {
  success: boolean
  request_id: string
  generated_at: string
  axis: 'days_left'
  date_effects_available: false
  basis: 'scenario'
  currency: 'INR'
  itinerary: Record<string, unknown>
  supported_days_left: { min: number; max: number }
  windows: CalendarWindow[]
  summary: CalendarSummary
  comparison_point: FareEstimate | null
  model: ModelRef
  methodology: string
  limitations: string[]
  provenance: CalendarProvenance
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
  /** Phase 25: additive reliability assessment. Null when the evidence is unavailable. */
  reliability?: ReliabilityAssessment | null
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

/* ------------------------------------------------------------- Phase 19 explanations */

export type ReconciliationStatus =
  | 'reconciled'
  | 'rounding_difference'
  | 'outside_tolerance'

export interface ExplanationReconciliation {
  method: string
  reconstructed_fare: number
  final_prediction: number
  difference_inr: number
  tolerance_inr: number
  status: ReconciliationStatus
  within_tolerance: boolean
  detail: string
}

export interface HumanExplanation {
  summary: string
  baseline_sentence: string
  strongest_influence: string
  bullets: string[]
  interpretation: string
  caveat: string
  generated_by: 'deterministic_template'
  language: 'en'
}

/** Reconciled Phase 19 response; a superset of the original explanation contract. */
export interface PredictionExplanationResponse extends ExplanationResponse {
  other_contributions_inr: number
  contributions_omitted: number
  net_feature_effect_inr: number
  feature_count_evaluated: number
  transformed_feature_count: number
  method: string
  method_detail: string
  shap_version: string | null
  reconciliation: ExplanationReconciliation
  human: HumanExplanation
  warnings: string[]
  disclaimer: string
}

export interface ExplanationAnswerResponse {
  success: boolean
  request_id: string
  question: string
  intent: string
  grounded: boolean
  answer: string
  facts_used: string[]
  limitations: string[]
  method: string
  assistant: 'deterministic_grounded_rules'
  disclaimer: string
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

/* ------------------------------------------------------------- Phase 24 model research */

/** Metric blocks are recorded artifact values; nothing is recomputed in the browser. */
export type ResearchMetrics = Record<string, number | string | null>

export interface ResearchSnapshot {
  experiment_id: string | null
  model_label: string | null
  model_family: string | null
  validation: ResearchMetrics
  test: ResearchMetrics
}

export interface ResearchImprovement {
  validation_mae_delta_inr: number | null
  validation_mae_pct: number | null
  test_mae_delta_inr: number | null
  test_mae_pct: number | null
  note: string | null
}

export interface ResearchLibraryStatus {
  available: boolean
  version: string | null
  reason: string | null
  status: 'AVAILABLE' | 'NOT AVAILABLE'
}

export interface ResearchOptimization {
  method: string
  grid_per_family: Record<string, number>
  max_per_family: number
  screen_rows: { train: number; validation: number }
  finalists_per_family: number
  ensemble_weight_step: number
}

export interface ResearchOverview {
  success: boolean
  source: 'phase_24'
  generated_utc: string | null
  status_active_model: string
  promotion: string
  active_model_unchanged: {
    path?: string
    sha256?: string
    bytes?: number
    unchanged?: boolean
  }
  frozen: ResearchSnapshot
  baseline: ResearchSnapshot
  improvement: ResearchImprovement
  optional_libraries: Record<string, ResearchLibraryStatus>
  optimization: ResearchOptimization
  experiments_completed: number
  experiments_failed: number
  comparison_available: boolean
  segments_available: boolean
  hzr_business: Record<string, unknown>
  note: string
}

export interface ResearchExperiment {
  experiment_id: string
  candidate_id: string | null
  model_family: string
  stage: string
  status: string
  val_mae: number | null
  test_mae: number | null
  fit_seconds: number | null
  artifact_saved: boolean | null
}

export interface ResearchExperiments {
  success: boolean
  total: number
  limit: number
  offset: number
  items: ResearchExperiment[]
  note: string
}

export interface ResearchComparisonRow {
  experiment_id: string
  model_label: string
  model_family: string
  stage: string
  val_mae: number | null
  val_rmse: number | null
  val_r2: number | null
  val_mape_pct: number | null
  val_bias: number | null
  test_mae: number | null
  test_rmse: number | null
  test_r2: number | null
  test_mape_pct: number | null
  test_bias: number | null
  fit_seconds: number | null
  inference_ms_per_1000: number | null
  model_bytes: number | null
  status: string
  [key: string]: string | number | null
}

export interface ResearchComparison {
  success: boolean
  count: number
  columns: string[]
  rows: ResearchComparisonRow[]
  ranking_rule: string
  note: string
}

export interface ResearchSegmentRow {
  group: string
  n: number
  sufficient_sample: boolean | null
  mae: number | null
  rmse: number | null
  bias: number | null
  mape_pct: number | null
  p90_abs_error: number | null
  median_actual: number | null
  median_predicted: number | null
}

export interface ResearchSegments {
  success: boolean
  dimension: string
  available_dimensions: string[]
  count: number
  limit: number
  offset: number
  items: ResearchSegmentRow[]
  note: string
}

export interface ResearchLeaderboard {
  success: boolean
  generated_utc: string | null
  status_active_model: string
  promotion: string
  frozen: ResearchSnapshot
  baseline: ResearchSnapshot
  improvement: ResearchImprovement
  ranking: ResearchComparisonRow[]
  rank_movement: {
    candidate_id: string | null
    model_family: string
    screen_rank: number
    screen_val_mae: number | null
    final_val_mae: number | null
    finalist: boolean
  }[]
  optimization: ResearchOptimization
  optional_libraries: Record<string, ResearchLibraryStatus>
  hzr_business: Record<string, unknown>
  artifacts: Record<string, string>
  note: string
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

/* ------------------------------------------------------------------ Phase 12–15 contracts */

export type CandidateKind = 'direct' | 'theoretical_connecting'
export type BudgetStatus = 'within' | 'over' | 'unknown'
export type Feasibility = 'feasible' | 'infeasible' | 'insufficient_evidence'

export interface RouteOptimizeInput {
  source_city: string
  destination_city: string
  cabin: string
  days_left?: number
  budget?: number
  airlines?: string[]
  max_duration_hours?: number
  duration?: number
}

export interface RankingComponent {
  name: string
  value: number
  note: string
}

export interface RouteCandidate {
  candidate_id: string
  kind: CandidateKind
  airline: string
  source_city: string
  destination_city: string
  via_city: string | null
  legs: string[]
  stops: number
  duration_hours: number | null
  duration_source: 'request' | 'corpus_median' | 'sum_of_legs' | 'unknown'
  duration_excludes_layover: boolean
  estimated_fare: number
  lower_bound: number | null
  upper_bound: number | null
  interval_width_inr: number | null
  relative_half_width_pct: number | null
  budget_status: BudgetStatus
  headroom_inr: number | null
  within_duration_limit: boolean | null
  preferred_airline: boolean
  rank: number
  score: number
  ranking_components: RankingComponent[]
  explanation: string[]
  warnings: string[]
  bookable: false
  data_quality: string
}

export interface RouteOptimizeResponse {
  success: boolean
  request_id: string
  generated_at: string
  source_city: string
  destination_city: string
  cabin: string
  days_left: number
  supported: boolean
  unsupported_reason: string | null
  direct_supported: boolean
  direct_estimate: FareEstimate | null
  budget: number | null
  feasibility: Feasibility
  candidates: RouteCandidate[]
  recommended_candidate_id: string | null
  recommendation: string
  ranking_method: string
  limitations: string[]
  model: ModelRef | null
  persisted: boolean
  persistence_note: string | null
  created_at: string
}

export interface AlternativesResponse {
  success: boolean
  request_id: string
  generated_at: string
  source_city: string
  destination_city: string
  cabin: string
  days_left: number
  supported: boolean
  unsupported_reason: string | null
  candidates: RouteCandidate[]
  ranking_method: string
  limitations: string[]
  created_at: string
}

export type AnomalyStatus = 'scored' | 'insufficient_evidence'
export type AnomalyClass = 'normal' | 'unusual' | 'highly_unusual'

export interface AnomalyDetectInput {
  airline: string
  source_city: string
  destination_city: string
  duration: number
  stops: string
  days_left: number
  cabin: string
  observed_fare: number
}

export interface ReferenceBaseline {
  reference_group: string
  sample_size: number
  median_inr: number
  mad_inr: number
  p10_inr: number
  p90_inr: number
  mean_inr: number
  minimum_sample: number
}

export interface AnomalyDetection {
  success: boolean
  request_id: string
  detected_at: string
  status: AnomalyStatus
  classification: AnomalyClass | null
  severity: 'none' | 'moderate' | 'high'
  direction: 'high' | 'low' | 'none'
  score: number | null
  method: string
  observed_fare: number
  expected_fare: number | null
  model_estimate: number | null
  residual_pct: number | null
  reason: string
  baseline: ReferenceBaseline | null
  data_source: string
  model: ModelRef | null
  persistence_note: string | null
  persisted: boolean
  limitations: string[]
  created_at: string
}

export interface AnomalyRecord {
  id: number
  request_id: string
  airline: string
  source_city: string
  destination_city: string
  cabin: string
  stops: number
  days_left: number
  duration_hours: number
  observed_fare: number
  expected_fare: number
  residual_pct: number | null
  score: number
  classification: string
  method: string
  reference_group: string
  reference_size: number
  data_sufficiency: string
  created_at: string
}

export interface AnomalyHistory {
  total: number
  limit: number
  offset: number
  items: AnomalyRecord[]
}

export interface AnomalySummary {
  total_events: number
  by_classification: Record<string, number>
  by_cabin: Record<string, number>
  insufficient_evidence_events: number
  note: string
}

export type AlertType =
  | 'predicted_fare_below'
  | 'predicted_fare_above'
  | 'estimate_change'
  | 'observed_fare_below'

export interface AlertCreateInput {
  name?: string
  source_city: string
  destination_city: string
  airline?: string | null
  cabin: string
  stops?: string
  days_left?: number
  duration?: number | null
  alert_type: AlertType
  threshold_fare?: number | null
  tolerance_pct?: number | null
  channel?: 'in_app' | 'email'
  cooldown_minutes?: number
  check_frequency?: 'hourly' | 'daily' | 'weekly'
  expires_at?: string | null
}

export interface AlertRecord {
  alert_id: string
  name: string | null
  source_city: string
  destination_city: string
  airline: string | null
  cabin: string
  alert_type: string
  status: 'active' | 'paused' | 'expired'
  threshold_fare: number | null
  tolerance_pct: number | null
  cooldown_minutes: number
  channel: string
  check_frequency: string
  consecutive_failures: number
  last_checked_at: string | null
  last_notified_at: string | null
  expires_at: string | null
  created_at: string
  updated_at: string
}

export interface AlertsList {
  total: number
  limit: number
  offset: number
  items: AlertRecord[]
}

export interface AlertEvaluation {
  alert_id: string
  evaluated_at: string
  status: string
  alert_type: string
  estimated_fare: number | null
  carrier: string | null
  threshold_fare: number | null
  change_pct: number | null
  message: string
  event_id: number | null
  notification_id: string | null
  notification_status: string | null
  persisted: boolean
}

export interface EvaluateAllResponse {
  evaluated: number
  triggered: number
  notifications_sent: number
  notifications_skipped: number
  results: AlertEvaluation[]
  provider_status: ProviderStatus
}

export interface ProviderStatus {
  providers: {
    provider: string
    available: boolean
    requires_credentials?: boolean
    note: string
  }[]
  default_channel: string
  live_observation_source: { available: boolean; note: string }
}

export interface NotificationRecord {
  notification_id: string
  alert_id: string
  channel: string
  status: 'sent' | 'skipped' | 'failed'
  title: string
  body: string
  detail: string | null
  created_at: string
  sent_at: string | null
}

export interface NotificationsList {
  total: number
  limit: number
  offset: number
  items: NotificationRecord[]
  provider_status: ProviderStatus
}

export interface EcoAssumption {
  topic: string
  statement: string
}

export interface EcoEstimateInput {
  source_city: string
  destination_city: string
  cabin?: string
  passengers?: number
  stops?: number
}

export interface EcoEstimateResponse {
  success: boolean
  request_id: string
  generated_at: string
  source_city: string
  destination_city: string
  cabin: string
  passengers: number
  stops: number
  distance_km: number
  distance_method: string
  distance_uplift_factor: number
  co2_kg_per_passenger: number
  co2e_kg_per_passenger: number
  co2_kg_total: number
  co2e_kg_total: number
  grams_co2e_per_passenger_km: number
  cabin_multiplier: number
  co2_factor_kg_per_pkm: number
  co2e_factor_kg_per_pkm: number
  factor_source: string
  factor_version: string
  methodology_version: string
  data_quality: string
  confidence: string
  assumptions: EcoAssumption[]
  limitations: string[]
  persisted: boolean
  created_at: string
}

export interface EcoComparisonRow {
  source_city: string
  destination_city: string
  cabin: string
  distance_km: number
  co2e_kg_per_passenger: number
  co2_kg_per_passenger: number
  rank: number
  difference_vs_lowest_kg: number
  difference_vs_lowest_pct: number | null
}

export interface EcoCompareResponse {
  success: boolean
  request_id: string
  generated_at: string
  cabin: string
  passengers: number
  rows: EcoComparisonRow[]
  lowest: EcoComparisonRow | null
  lowest_note: string
  methodology_version: string
  factor_source: string
  factor_version: string
  assumptions: EcoAssumption[]
  limitations: string[]
  created_at: string
}

export interface EcoMethodology {
  methodology_version: string
  factor_source: string
  factor_version: string
  units: Record<string, string>
  co2_factor_kg_per_pkm: number
  co2e_factor_kg_per_pkm: number
  cabin_multipliers: Record<string, number>
  distance_method: string
  distance_uplift_factor: number
  per_stop_uplift: number
  city_reference_points: Record<string, { lat: number; lon: number }>
  assumptions: EcoAssumption[]
  limitations: string[]
  co2_vs_co2e: string
  formula: string
}

/* ------------------------------------------------------------------ Phase 18 batch upload */

export type BatchRowStatus = "valid" | "warning" | "invalid" | "predicted" | "prediction_failed"
export type BatchJobStatus = "awaiting_prediction" | "predicted"

export interface BatchLimits {
  max_upload_bytes: number
  max_rows: number
  max_columns: number
  max_cell_chars: number
  max_processing_seconds: number
  retention_minutes: number
  max_concurrent_jobs: number
  supported_formats: string[]
}

/** The result of a no-limit upload: a summary plus a downloadable results CSV. */
export interface BatchUnlimitedResult {
  job_id: string
  filename: string
  size_bytes: number
  columns: string[]
  rows_total: number
  predicted_rows: number
  invalid_rows: number
  failed_rows: number
  mean_fare: number | null
  min_fare: number | null
  max_fare: number | null
  duration_seconds: number
  error_counts: Record<string, number>
  file_warnings: string[]
  download_url: string
  retention_note: string
}

export interface BatchColumnMappingEntry {
  input_field: string
  column: string | null
  required: boolean
  matched: boolean
  note: string | null
}

export interface BatchMappingReport {
  mapping: Record<string, string | null>
  detected: string[]
  missing: string[]
  extra: string[]
  ignored_columns: string[]
  conversions: string[]
  warnings: string[]
  actual_fare_column: string | null
}

export interface BatchRowIssue {
  code: string
  field: string | null
  message: string
}

export interface BatchRowResult {
  row_number: number
  source_row: number
  status: BatchRowStatus
  inputs: Record<string, string>
  issues: BatchRowIssue[]
  warnings: string[]
  predicted_fare: number | null
  interval_lower: number | null
  interval_upper: number | null
  model_version: string | null
  actual_fare: number | null
  error_pct: number | null
}

export interface BatchValidationSummary {
  total_rows: number
  blank_rows: number
  valid_rows: number
  warning_rows: number
  invalid_rows: number
  error_counts: Record<string, number>
}

export interface BatchDatasetInfo {
  job_id: string
  status: BatchJobStatus
  filename: string
  size_bytes: number
  file_format: string
  encoding: string | null
  sheet_name: string | null
  uploaded_at: string
  expires_at: string
  model_version: string | null
}

export interface BatchUploadResponse extends BatchDatasetInfo {
  limits: BatchLimits
  columns: string[]
  mapping: BatchMappingReport
  mapping_entries: BatchColumnMappingEntry[]
  preview: Record<string, string>[]
  preview_truncated: boolean
  validation: BatchValidationSummary
  issues: BatchRowResult[]
  issues_truncated: boolean
  file_warnings: string[]
  disclaimer: string
  retention_note: string
}

export interface BatchDistributionBucket {
  label: string
  lower: number
  upper: number
  count: number
}

export interface BatchPredictionSummary {
  rows_total: number
  valid_rows: number
  invalid_rows: number
  predicted_rows: number
  failed_rows: number
  duration_ms: number
  model_version: string
  mean_fare: number | null
  min_fare: number | null
  max_fare: number | null
  mean_interval_width: number | null
  distribution: BatchDistributionBucket[]
  stopped_at_time_limit: boolean
  max_processing_seconds: number
  already_processed: boolean
  evaluation_enabled: boolean
}

export interface BatchPagination {
  total: number
  limit: number
  offset: number
  query: string | null
  sort: string
  order: "asc" | "desc"
}

export interface BatchResults {
  job_id: string
  status: BatchJobStatus
  generated_at: string
  model_version: string | null
  disclaimer: string
  interval_note: string
  validation: BatchValidationSummary
  summary: BatchPredictionSummary | null
  pagination: BatchPagination
  items: BatchRowResult[]
  evaluation_enabled: boolean
}

/* ------------------------------------------------------------------ Phase 21 model evaluation */

export type EvaluationModelStatus = 'active' | 'experimental'

export interface EvaluationModel {
  key: string
  name: string
  algorithm: string
  status: EvaluationModelStatus
  approved: boolean
  cv_mae: number
  cv_mae_std: number | null
  validation_mae: number
  validation_rmse: number | null
  test_mae: number
  test_rmse: number
  test_r2: number
  test_mdape_pct: number | null
  test_p90_abs_error: number | null
  test_bias: number | null
  fit_seconds: number | null
  artifact_bytes: number | null
  canonical_prediction: number | null
}

export interface SelectionGuard {
  key: string
  label: string
  threshold: string
  passed: boolean
  evidence: string
}

export interface EvaluationSelection {
  selected: string
  retain_original: boolean
  rationale: string
  baseline: Record<string, unknown>
  guards: SelectionGuard[]
  candidates: {
    model: string
    validation_mae: number
    validation_rmse: number
    validation_r2?: number | null
    cv_mae_mean: number
    train_validation_gap_mae?: number | null
    cv_mae_std: number
    val_improvement_pct: number
    cv_delta_pct: number
    rmse_delta_pct: number
    gap_ratio: number
    eligible: boolean
  }[]
  rule: Record<string, unknown>
  test_split_used: boolean
}

export interface EvaluationOverview {
  success: boolean
  source: string
  active_model: EvaluationModel
  best_test_candidate: EvaluationModel
  active_statement: string
  hgb_statement: string
  approved_model_key: string
  evaluated_model_count: number
  candidate_count: number
  experimental_candidate_count: number
  selection: EvaluationSelection
  note: string
}

export interface EvaluationModels {
  success: boolean
  source: string
  count: number
  models: EvaluationModel[]
  note: string
}

export interface EvaluationComparison {
  success: boolean
  source: string
  models: EvaluationModel[]
  metric_definitions: { key: string; label: string; direction: string; unit: string }[]
  note: string
}

export interface EvaluationRouteRow {
  level: string
  n: number
  baseline_mae: number
  baseline_rmse?: number | null
  baseline_r2?: number | null
  candidate_mae: number
  candidate_rmse?: number | null
  candidate_r2?: number | null
  delta_mae: number
  delta_mae_pct: number
  better: 'original' | 'candidate' | 'tie'
  small_sample: boolean
  is_documented_weak_segment: boolean
  warning: string | null
}

export interface EvaluationRouteResponse {
  success: boolean
  source: string
  candidate_key: string
  candidate_name: string
  total: number
  limit: number
  offset: number
  items: EvaluationRouteRow[]
  note: string
}

export interface EvaluationAirlineRow {
  level: string
  n: number
  baseline_mae: number
  baseline_rmse?: number | null
  baseline_r2?: number | null
  candidate_mae: number
  candidate_rmse?: number | null
  candidate_r2?: number | null
  delta_mae: number
  delta_mae_pct: number
  better: 'original' | 'candidate' | 'tie'
  small_sample: boolean
  warning: string | null
}

export interface EvaluationAirlineResponse {
  success: boolean
  source: string
  candidate_key: string
  candidate_name: string
  total: number
  limit: number
  offset: number
  items: EvaluationAirlineRow[]
  note: string
}

export interface EvaluationCabinRow {
  level: string
  n: number
  baseline_mae: number
  warning?: string | null
  baseline_rmse: number
  baseline_r2: number | null
  candidate_mae: number
  candidate_rmse: number
  candidate_r2: number | null
  delta_mae: number
  delta_mae_pct: number
  better: 'original' | 'candidate' | 'tie'
  small_sample: boolean
}

export interface EvaluationCabinResponse {
  success: boolean
  source: string
  candidate_key: string
  candidate_name: string
  total: number
  limit: number
  offset: number
  items: EvaluationCabinRow[]
  economy_regression_pct: number | null
  note: string
}

export interface EvaluationResidual {
  success: boolean
  source: string
  test_rows: number
  by_model: Record<string, Record<string, number | null>>
  error_by_actual_price_decile: {
    model: string
    actual_decile: number
    n: number
    mae: number
    bias: number
  }[]
  weak_segment: {
    model: string
    n: number
    mae: number
    rmse: number
    bias: number
  }[]
  percentiles: { model: string; p50_abs: number | null; p90_abs: number | null; p95_abs: number | null; p99_abs: number | null }[]
  histogram_available: boolean
  histogram_reason: string
  actual_vs_predicted_available: boolean
  actual_vs_predicted_reason: string
  note: string
}

export interface EvaluationExperiment {
  model_key: string
  name: string
  status: EvaluationModelStatus
  algorithm: string
  training_configuration: Record<string, unknown>
  search: Record<string, unknown> | null
  cv_strategy: string
  random_seed: number | null
  training_seconds: number | null
  search_seconds: number | null
  cv_seconds: number | null
  artifact_bytes: number | null
  predict_ms_per_1000_rows: number | null
  test_mae: number
  test_rmse: number
  test_r2: number
  result: string
}

export interface EvaluationExperiments {
  success: boolean
  source: string
  experiments: EvaluationExperiment[]
  note: string
}

export interface EvaluationLimitations {
  success: boolean
  source: string
  dataset: Record<string, unknown>
  evaluation: Record<string, unknown>
  limitations: string[]
  source_references: string[]
  note: string
}

export interface BatchErrors {
  job_id: string
  total_rows: number
  invalid_rows: number
  failed_prediction_rows: number
  error_counts: Record<string, number>
  rows: BatchRowResult[]
  truncated: boolean
  file_warnings: string[]
  message: string
}

/* ---------------------------------------------------------------- Phase 23 data intelligence */

export type DataProviderKind = 'file_upload' | 'authorized_api'
export type IngestionJobStatus = 'preview' | 'completed' | 'completed_with_rejections' | 'failed'
export type IngestionRowStatus = 'accepted' | 'warning' | 'rejected' | 'duplicate'

export interface DataProviderStatus {
  provider_id: string
  label: string
  kind: DataProviderKind
  available: boolean
  configured: boolean
  reason: string
  required_credentials: string[]
  live_data: boolean
}

export interface DataProvidersResponse {
  providers: DataProviderStatus[]
  live_data_available: boolean
  file_import_available: boolean
  message: string
  disclaimer: string
}

export interface IngestionCounts {
  total_rows: number
  blank_rows: number
  accepted_rows: number
  warning_rows: number
  rejected_rows: number
  duplicate_rows: number
  inserted_rows: number
  error_counts: Record<string, number>
}

export interface IngestionJob {
  job_id: string
  status: IngestionJobStatus
  provider: string
  provider_kind: DataProviderKind
  filename: string
  file_format: string
  size_bytes: number
  counts: IngestionCounts
  attempt_count: number
  error_message: string | null
  created_at: string | null
  completed_at: string | null
}

export interface IngestionMappingReport {
  mapping: Record<string, string | null>
  detected: string[]
  missing: string[]
  extra: string[]
  conversions: string[]
  warnings: string[]
}

export interface IngestionPreviewRow {
  row_number: number
  source_row: number
  source_provider: string
  source_reference: string | null
  origin: string
  destination: string
  airline: string
  cabin_class: string
  observed_fare: number | null
  currency: string
  observation_timestamp_utc: string | null
  departure_datetime_utc: string | null
  quality_status: IngestionRowStatus
  issue_count: number
}

export interface IngestionIssue {
  row_number: number
  source_row: number
  severity: 'rejected' | 'warning'
  code: string
  field: string | null
  message: string
}

export interface IngestionPreview {
  job: IngestionJob | null
  preview_only: boolean
  inserted_rows: number
  attempt_count: number
  filename: string
  file_format: string
  size_bytes: number
  encoding: string | null
  sheet_name: string | null
  columns: string[]
  mapping: IngestionMappingReport
  preview: IngestionPreviewRow[]
  preview_truncated: boolean
  validation: IngestionCounts
  issues: IngestionIssue[]
  issues_truncated: boolean
  file_warnings: string[]
  catalogue_checks_available: boolean
  data_classification: string
  disclaimer: string
}

export interface IngestionImport {
  job: IngestionJob | null
  preview_only: boolean
  inserted_rows: number
  attempt_count: number
  validation: IngestionCounts
  data_classification: string
  disclaimer: string
}

export interface IngestionJobs {
  total: number
  limit: number
  offset: number
  items: IngestionJob[]
}

export interface IngestionReport {
  job: IngestionJob
  total: number
  limit: number
  offset: number
  issues: IngestionIssue[]
  data_classification: string
  disclaimer: string
}

export interface FareObservation {
  observation_id: string
  source_provider: string
  source_reference: string | null
  origin: string
  destination: string
  airline: string
  cabin_class: string
  observed_fare: number
  currency: string
  observation_timestamp_utc: string | null
  collection_timestamp_utc: string | null
  departure_datetime_utc: string | null
  booking_datetime_utc: string | null
  stops: number | null
  flight_duration_hours: number | null
  data_quality_status: 'accepted' | 'warning'
  provenance_metadata: Record<string, unknown> | null
  is_live: boolean
  data_classification: string
  created_at: string | null
}

export interface FareObservations {
  total: number
  limit: number
  offset: number
  items: FareObservation[]
  disclaimer: string
}

export interface FareHistoryPoint {
  observation_id: string
  observed_at: string | null
  departure_datetime_utc: string | null
  fare: number
  currency: string
  airline: string
  cabin_class: string
  source_provider: string
  data_quality_status: string
  stops: number | null
}

export interface FareHistoryMonth {
  period: string
  observations: number
  median_fare: number
  min_fare: number
  max_fare: number
}

export interface FareHistory {
  origin: string
  destination: string
  cabin_class: string | null
  points: FareHistoryPoint[]
  monthly: FareHistoryMonth[]
  summary: {
    observations: number
    min_fare: number
    median_fare: number
    max_fare: number
    currency: string
    first_observed_at: string | null
    last_observed_at: string | null
  } | null
  mixed_currency: boolean
  currencies: string[]
  limited_to: number
  note: string
  data_classification: string
  disclaimer: string
}

export interface DataQualitySummary {
  observations: {
    total_observations: number
    by_status: Record<string, number>
    by_provider: Record<string, number>
    by_cabin: Record<string, number>
    route_count: number
    airline_count: number
    latest_observed_at: string | null
    earliest_observed_at: string | null
  }
  ingestion: {
    jobs_total: number
    jobs_considered: number
    rejected_by_code: Record<string, number>
    warnings_by_code: Record<string, number>
  }
  checks: { code: string; label: string; severity: 'rejected' | 'warning' }[]
  data_classification: string
  disclaimer: string
}

/* ------------------------------------------------------- Phase 25 route reliability */

export type ReliabilityCategory =
  | 'HIGH'
  | 'MODERATE'
  | 'LOW'
  | 'INSUFFICIENT_EVIDENCE'
  | 'UNSUPPORTED_INPUT'

export type EvidenceStatus = 'insufficient' | 'limited' | 'moderate' | 'strong'

export interface ReliabilitySegment {
  group: string
  n: number
  mae: number | null
  rmse: number | null
  median_abs_error: number | null
  p90_abs_error: number | null
  mean_residual: number | null
  median_residual: number | null
  underprediction_pct: number | null
  overprediction_pct: number | null
  coverage_pct: number | null
  mean_interval_width: number | null
  bias_ratio: number | null
  evidence_status: EvidenceStatus
  reliability_status: 'insufficient' | 'weak' | 'acceptable'
  reliability_category: ReliabilityCategory
}

export interface ReliabilityRouteRow extends ReliabilitySegment {
  route_id: string
  source_city: string
  destination_city: string
}

export interface ReliabilityOverview {
  success: boolean
  evidence_version: string
  generated_utc: string | null
  status_active_model: string
  active_model: {
    path?: string
    sha256?: string
    bytes?: number
    version?: string
    display_name?: string
  }
  evaluation: {
    evaluation_split?: string
    n?: number
    mae?: number
    rmse?: number
    median_abs_error?: number
    p90_abs_error?: number
    mean_residual?: number
    coverage_pct?: number
    mean_interval_width?: number
  }
  routes: {
    total: number
    supported: number
    insufficient: number
    limited: number
    weak: number
    weak_routes: { route: string; n: number; mae: number | null; bias: number | null }[]
  }
  segments: {
    dimensions: string[]
    counts: Record<string, number>
    min_observations: number
    evidence_buckets: Record<string, string>
  }
  calibration: {
    available: boolean
    method?: string
    levels?: string[]
    default_level?: string
    by_cabin?: Record<
      string,
      { n_calibration: number; half_width_inr: number | null; coverage_pct: number | null }
    >
    overall?: Record<
      string,
      {
        half_width_inr: number | null
        attainable: boolean
        coverage: { n: number; coverage_pct: number | null; mean_width_inr: number | null }
      }
    >
    phase3_delta?: Record<
      string,
      { phase3_half_width_inr: number | null; phase25_half_width_inr: number | null; delta_inr: number | null }
    >
  }
  ood: {
    known_airlines: number
    known_routes: number
    known_route_airline_pairs: number
    rare_route_airline_pairs: number
    unseen_route_airline_pairs: number
    numeric_bands: Record<string, { p01?: number; p50?: number; p99?: number; iqr?: number }>
  }
  hyderabad_bangalore: {
    all_cabins?: ReliabilitySegment | null
    business?: {
      n: number
      mae: number
      mean_residual: number
      overprediction_pct: number
      residual_p05: number
      residual_p95: number
      coverage_pct: number | null
      actual_median: number
      predicted_median: number
    } | null
    phase3_reference?: { mae: number; bias: number; n: number } | null
    conclusion?: string[]
  }
  note: string
}

export interface ReliabilityRoutes {
  success: boolean
  total: number
  limit: number
  offset: number
  items: ReliabilityRouteRow[]
  min_observations: number
  evidence_version: string
}

export interface ReliabilityRouteDetail {
  success: boolean
  route_id: string
  source_city: string
  destination_city: string
  overall: ReliabilitySegment | null
  by_cabin: (ReliabilitySegment & { half_width_inr?: number | null; coverage_note?: string | null })[]
  by_airline: ReliabilitySegment[]
  calibration: {
    available: boolean
    default_level?: number
    half_width_by_cabin: Record<string, number | null>
    note?: string
  }
  warnings: string[]
  evidence_version: string
}

export interface ReliabilityCalibration {
  success: boolean
  available: boolean
  method?: string | null
  calibration_split?: string | null
  evaluation_split?: string | null
  default_level?: number | null
  by_cabin: {
    cabin: string
    n_calibration: number
    levels: {
      nominal: number
      half_width_inr: number | null
      attainable: boolean
      coverage_pct: number | null
      coverage_n: number | null
    }[]
  }[]
  overall: {
    nominal: number
    half_width_inr: number | null
    attainable: boolean
    coverage_pct: number | null
    coverage_n: number | null
  }[]
  phase3_reference: Record<string, unknown>
  phase3_comparison: Record<
    string,
    { phase3_half_width_inr: number | null; phase25_half_width_inr: number | null; delta_inr: number | null }
  >
  caveat?: string | null
  evidence_version: string
}

export interface ReliabilityOodStatus {
  success: boolean
  available: boolean
  evidence_version: string
  known_airlines: number
  known_routes: number
  known_route_airline_pairs: number
  rare_route_airline_pairs: number
  numeric_bands: Record<string, { min?: number; max?: number; p01?: number; p50?: number; p99?: number; iqr?: number; n?: number }>
  thresholds: Record<string, unknown>
  rare_examples: { pair: string; training_rows: number }[]
  categories: { airline?: string[]; cabin?: string[]; city?: string[] }
  note: string
}

export interface ReliabilityOodFlag {
  dimension: string
  value: unknown
  kind: 'invalid' | 'unseen' | 'rare' | 'unusual'
  severity: 'low' | 'medium' | 'high'
  explanation: string
  reference: Record<string, unknown>
}

export interface ReliabilityAssessment {
  evidence_version: string
  reliability_category: ReliabilityCategory
  confidence_is_probability: boolean
  evidence_status: EvidenceStatus | null
  calibration_status: 'validated' | 'unavailable'
  prediction_interval: {
    level: number
    lower: number | null
    upper: number | null
    half_width_inr: number | null
    method: string
    calibration_status: 'validated' | 'unavailable'
    measured_coverage_pct: number | null
    /** Which width produced these bounds. */
    source?: 'served-phase3-conformal' | 'phase25-calibration' | null
    note: string
  } | null
  segment: {
    level: string
    group: string
    n: number
    mae: number | null
    bias: number | null
    coverage_pct: number | null
    reliability_status: string
  } | null
  segment_hierarchy: { level: string; group: string; n: number; selected: boolean }[]
  /** Route-level evidence beside the selected slice. */
  route_context?: {
    route: string
    n: number | null
    mae: number | null
    bias: number | null
    category: ReliabilityCategory | null
    weak: boolean
  } | null
  ood: {
    flag_count: number
    highest_severity: string
    by_kind: Record<string, number>
    is_ood: boolean
    flags: ReliabilityOodFlag[]
  }
  fallback: {
    outcome: string
    serves_prediction: boolean
    reason: string
  }
  explanation: string
  rules: { rule: string; passed: boolean; detail: string }[]
}

/* ---------------------------------------------------- Phase 26 temporal intelligence (read-only) */

/** Descriptive fare summary. Every value is computed from recorded observations. */
export interface TemporalStats {
  n: number
  mean: number | null
  median: number | null
  min: number | null
  max: number | null
  std: number | null
  p25: number | null
  p50: number | null
  p75: number | null
  p90: number | null
  iqr: number | null
  outlier_count: number
  outlier_pct: number | null
  trimmed_n: number
  trimmed_mean: number | null
  trimmed_median: number | null
  insufficient: boolean
}

export interface TemporalCapability {
  historical_distribution: string
  booking_window_analysis: string
  route_and_airline_comparison: string
  true_time_series_forecasting: string
  code: string
  reason: string
}

export interface TemporalOverview {
  evidence_version: string
  active_model: {
    path?: string
    sha256?: string
    bytes?: number
    version?: string
    estimator?: string
    sha256_matches?: boolean
  }
  dataset: {
    path?: string | null
    sha256?: string | null
    rows: number
    rows_accepted: number
    rows_rejected: number
  }
  coverage: {
    routes: number
    airlines: number
    cabins: number
    days_left_min: number
    days_left_max: number
    booking_window_buckets: number
  }
  capability: TemporalCapability
  note: string
}

export interface TemporalBucket extends TemporalStats {
  bucket: string
  label: string
  min_days: number
  max_days: number
  share_pct: number
}

export interface TemporalBookingWindows {
  buckets: TemporalBucket[]
  adjacent_overlap: { from: string; to: string; overlap: boolean | null }[]
  observed_range: { min: number | null; max: number | null }
  summary: {
    lowest_median_bucket: string | null
    lowest_median_inr: number | null
    highest_median_bucket: string | null
    highest_median_inr: number | null
    span_inr: number | null
    span_pct_of_lowest: number | null
    corpus_median_inr: number | null
    interpretation: string
  }
  by_cabin: { cabin: string; buckets: TemporalBucket[] }[]
  by_airline: { airline: string; buckets: TemporalBucket[] }[]
  unit: string
  selected: Record<string, unknown> | null
  applied_filter: { cabin: string | null; airline: string | null }
}

export interface TemporalDistributionRow extends TemporalStats {
  cabin?: string
  airline?: string
  route?: string
  stops?: string
  duration_bucket?: string
}

export interface TemporalFareDistribution {
  overall: TemporalStats
  by_cabin: TemporalDistributionRow[]
  by_airline: TemporalDistributionRow[]
  by_route: TemporalDistributionRow[]
  by_stops: TemporalDistributionRow[]
  by_duration: TemporalDistributionRow[]
  unit: string
  note: string
  applied_filter: { cabin?: string | null }
}

export interface TemporalReliability {
  category?: string | null
  status?: string | null
  evidence_status?: string | null
  mae?: number | null
  bias?: number | null
  coverage_pct?: number | null
  evaluation_n?: number | null
  source?: string
}

export interface TemporalRouteRow extends TemporalStats {
  route_id: string
  source_city: string
  destination_city: string
  cabins: { cabin: string; n: number }[]
  airlines: { airline: string; n: number; share_pct: number }[]
  airline_count: number
  booking_window: { bucket: string; median: number | null; p25: number | null; p75: number | null; n: number }[]
  reliability: TemporalReliability | null
  evidence_status: string | null
}

export interface TemporalRoutes {
  total: number
  limit: number
  offset: number
  items: TemporalRouteRow[]
  note: string
  sort: string
  order: string
}

export interface TemporalAirlineRow extends TemporalStats {
  airline: string
  routes_served: number
  cabins: (TemporalStats & { cabin: string; comparison: string })[]
  comparison: string
  booking_window: { bucket: string; median: number | null; p25: number | null; p75: number | null; n: number }[]
  reliability: TemporalReliability | null
}

export interface TemporalAirlines {
  total: number
  items: TemporalAirlineRow[]
  comparison_note: string
  reference_median_by_cabin: Record<string, number>
  applied_filter: { cabin: string | null }
}

export interface TemporalCabins {
  items: (TemporalStats & {
    cabin: string
    route_count: number
    airline_count: number
    booking_window: { bucket: string; median: number | null; p25: number | null; p75: number | null; n: number }[]
  })[]
  note: string
}

export interface TemporalMetrics {
  n: number
  mae: number
  rmse: number
  r2: number | null
  mean_residual: number
}

export interface TemporalExperiment {
  experiment_id: string
  model_name: string
  status: string
  status_active_model: string
  family?: string
  configuration?: string
  train_rows?: number
  validation_rows?: number
  test_rows?: number
  validation?: TemporalMetrics
  test?: TemporalMetrics
  active_model_test?: TemporalMetrics
  validation_delta_vs_active_mae?: number
  test_delta_vs_active_mae?: number
  better_than_active_on_validation?: boolean
  test_interval?: {
    nominal_pct: number
    empirical_coverage_pct: number
    mean_width_inr: number
    median_width_inr: number
    p90_width_inr: number
    negative_width_rows: number
  }
  limitations?: string
}

export interface TemporalExperiments {
  generated_utc: string | null
  seed: number | null
  sample_rows: number | null
  total: number
  items: TemporalExperiment[]
  active_model: string
  promotion_policy: string
}

export interface TemporalForecastResearch {
  generated_utc: string | null
  capability: TemporalCapability
  target: string
  why_no_time_series: string[]
  protocol: Record<string, string>
  experiments: TemporalExperiment[]
  calibration: {
    artifact?: string
    version?: string
    method?: string
    levels?: Record<string, { half_width_inr: number; coverage_pct: number; calibration_rows: number; evaluation_rows: number }>
  }
  decision: { promoted: boolean; active_model: string; reason: string }
  active_model_note: string
}

export interface TemporalLimitations {
  evidence_version: string
  capability: TemporalCapability
  items: { id: string; title: string; detail: string }[]
  notice: string
}
