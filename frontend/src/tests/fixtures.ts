/**
 * Recorded backend payloads.
 *
 * Every object below was captured from a running Phase 4 API on 2026-11-15 (see
 * `docs/phase5/API_INTEGRATION.md` for the commands). They are used only as test doubles for the
 * network layer — the application itself never ships hardcoded fares or SHAP values.
 */
import type {
  AdviceResponse,
  AirlinesResponse,
  CabinsResponse,
  ExplanationResponse,
  FareCalendarResponse,
  HealthResponse,
  ModelInfoResponse,
  PaginatedPredictions,
  PredictionResponse,
  RoutesResponse,
  StopsResponse,
} from '../lib/api/types'

export const predictionResponse: PredictionResponse = {
  success: true,
  request_id: '9e42cea5b6e64948aa7f0b3522399ecb',
  prediction: {
    estimated_fare: 3390.58,
    currency: 'INR',
    lower_bound: 1519.43,
    upper_bound: 5261.73,
    interval_nominal_coverage: 0.8,
    interval_empirical_coverage_pct: 81.92,
    interval_method: 'split conformal (Mondrian by cabin)',
    interval_note:
      'model-error bounds from split conformal prediction, not a guaranteed airfare range',
  },
  model: {
    name: 'Random Forest',
    version: 'phase3-v1.0.0',
    family: 'bagging',
    algorithm: 'random_forest',
  },
  resolved_inputs: {
    airline: 'IndiGo',
    cabin: 'Economy',
    source_city: 'Delhi',
    destination_city: 'Mumbai',
    duration: 2.17,
    stops: 0,
    days_left: 15,
    departure_slot: 'Morning',
    arrival_slot: 'Afternoon',
  },
  warnings: ['DEPARTURE_SLOT_DEFAULTED to Morning', 'ARRIVAL_SLOT_DEFAULTED to Afternoon'],
  disclaimer:
    'Model estimate from historical dataset patterns — not a live airline quotation. No departure date or booking timestamp exists in the training data, so no calendar, seasonal or future-date effect is modelled.',
  persisted: true,
  created_at: '2026-11-15T12:26:28.240669Z',
  message: 'Estimated airfare generated successfully.',
}

export const explanationResponse: ExplanationResponse = {
  success: true,
  request_id: 'f0b75ec95c45477abaf2578484adc455',
  prediction: predictionResponse.prediction,
  model: predictionResponse.model,
  baseline_fare: 21047.5,
  contributions: [
    {
      feature: 'class',
      label: 'Class',
      contribution_inr: -9122.73,
      direction: 'decreases_fare',
      impact_share_pct: 46.67,
      input_value: 'Economy',
    },
    {
      feature: 'duration_minutes',
      label: 'Duration minutes',
      contribution_inr: -2900.15,
      direction: 'decreases_fare',
      impact_share_pct: 14.84,
      input_value: '2.17 h (130 min)',
    },
    {
      feature: 'total_stops',
      label: 'Total stops',
      contribution_inr: -1301.18,
      direction: 'decreases_fare',
      impact_share_pct: 6.66,
      input_value: '0',
    },
    {
      feature: 'is_nonstop',
      label: 'Is nonstop',
      contribution_inr: -1264.05,
      direction: 'decreases_fare',
      impact_share_pct: 6.47,
      input_value: null,
    },
    {
      feature: 'is_low_cost',
      label: 'Is low cost',
      contribution_inr: -1200.11,
      direction: 'decreases_fare',
      impact_share_pct: 6.14,
      input_value: null,
    },
    {
      feature: 'airline',
      label: 'Airline',
      contribution_inr: -902.62,
      direction: 'decreases_fare',
      impact_share_pct: 4.62,
      input_value: 'IndiGo',
    },
    {
      feature: 'days_left',
      label: 'Days left',
      contribution_inr: 944.2,
      direction: 'increases_fare',
      impact_share_pct: 4.83,
      input_value: '15',
    },
  ],
  positive_total_inr: 944.2,
  negative_total_inr: -18601.12,
  methodology:
    'SHAP TreeExplainer on the selected tree model, evaluated on this exact encoded row. Attributions are additive: baseline + sum(contributions) equals the point estimate.',
  caveat:
    'Feature contributions explain how this model reached its estimate. They are not causal effects and do not imply what would happen if the input changed.',
  explanation_cached: false,
  created_at: '2026-11-15T12:26:29.100000Z',
}

export const adviceResponse: AdviceResponse = {
  success: true,
  request_id: 'af73acf4a0ca4c0f8a187b8d293786b7',
  generated_at: '2026-11-17T06:39:02.000000Z',
  decision: 'wait',
  reason_code: 'quote_above_band',
  confidence: 'low',
  prediction: predictionResponse.prediction,
  model: predictionResponse.model,
  quote_comparison: {
    quoted_fare: 6500,
    delta_inr: 3109.42,
    delta_pct: 91.71,
    position: 'above',
    within_interval: false,
    lower_bound: 1519.43,
    upper_bound: 5261.73,
  },
  potential_savings: {
    low_inr: 1238.27,
    high_inr: 3109.42,
    note: 'A possible overpayment against the model estimate, not a guaranteed saving: the model does not forecast fares, so a cheaper price cannot be promised.',
  },
  budget: { max_budget: null, within_budget: null, headroom_inr: null },
  rationale:
    "The quoted 6,500.00 INR is above the model's upper bound of 5,261.73 INR, so it is poor value against the model's expectation of 3,390.58 INR. WAIT here means \"do not accept this quote yet\" — it is not a forecast that the fare will fall.",
  key_factors: [
    'quote_above_model_band',
    'interval_width_110.37pct_of_estimate',
    'risk_medium_tolerance_1.0',
  ],
  limitations: [
    'The model estimates a fare from historical patterns; it does not forecast future prices.',
  ],
  provenance: {
    source: 'model_estimate',
    observed: false,
    model_version: 'phase3-v1.0.0',
    confidence: 'low',
    generated_at: '2026-11-17T06:39:02.000000Z',
    limitations: [
      'The model estimates a fare from historical patterns; it does not forecast future prices.',
    ],
  },
  persisted: true,
  scenario_id: 'af73acf4a0ca4c0f8a187b8d293786b7',
  recommendation_id: 7,
  created_at: '2026-11-17T06:39:02.000000Z',
}

export const adviceInsufficientResponse: AdviceResponse = {
  ...adviceResponse,
  request_id: 'b4d0e6f4b8c24f0c9e2a1d7c6f3b5a91',
  decision: 'insufficient_evidence',
  reason_code: 'no_quote',
  confidence: 'unknown',
  quote_comparison: null,
  potential_savings: null,
  rationale:
    'No quoted fare was supplied, so the service cannot compare your price with the model estimate of 3,390.58 INR.',
  key_factors: ['interval_width_110.37pct_of_estimate', 'risk_medium_tolerance_1.0'],
  provenance: { ...adviceResponse.provenance, confidence: 'unknown' },
  scenario_id: 'b4d0e6f4b8c24f0c9e2a1d7c6f3b5a91',
  recommendation_id: 8,
}

/**
 * Fare-calendar test doubles.
 *
 * These are **not** recorded payloads: the Phase 3 artefact (`models/phase3/best_model.joblib`, a
 * gitignored release asset) is not provisioned in every workspace, so the values below could not be
 * captured from a running API here. The 15-day Delhi→Mumbai Economy band the project documents
 * (3,390.58 [1,519.43, 5,261.73]) sets the half-width used per window; the per-window estimates are
 * illustrative and exist only to exercise rendering. They are never shipped to the application.
 */
export const fareCalendarResponse: FareCalendarResponse = {
  success: true,
  request_id: 'c1a4f0b7e2d94f2d8a6c3b5e7f901234',
  generated_at: '2026-11-20T09:00:00.000000Z',
  axis: 'days_left',
  date_effects_available: false,
  basis: 'scenario',
  currency: 'INR',
  itinerary: {
    airline: 'IndiGo',
    cabin: 'Economy',
    source_city: 'Delhi',
    destination_city: 'Mumbai',
    duration: 2.17,
    stops: 0,
  },
  supported_days_left: { min: 1, max: 49 },
  windows: [
    {
      days_left: 21,
      estimated_fare: 4900.0,
      lower_bound: 3028.85,
      upper_bound: 6771.15,
      interval_nominal_coverage: 0.8,
      interval_empirical_coverage_pct: 81.92,
      confidence: 'low',
      rank: 1,
      label: 'lowest',
      is_lowest: true,
      is_highest: false,
      difference_from_lowest_inr: 0.0,
      difference_from_lowest_pct: 0.0,
      overlaps_lowest_interval: false,
    },
    {
      days_left: 28,
      estimated_fare: 5200.0,
      lower_bound: 3328.85,
      upper_bound: 7071.15,
      interval_nominal_coverage: 0.8,
      interval_empirical_coverage_pct: 81.92,
      confidence: 'low',
      rank: 2,
      label: 'typical',
      is_lowest: false,
      is_highest: false,
      difference_from_lowest_inr: 300.0,
      difference_from_lowest_pct: 6.12,
      overlaps_lowest_interval: true,
    },
    {
      days_left: 14,
      estimated_fare: 5300.0,
      lower_bound: 3428.85,
      upper_bound: 7171.15,
      interval_nominal_coverage: 0.8,
      interval_empirical_coverage_pct: 81.92,
      confidence: 'low',
      rank: 3,
      label: 'typical',
      is_lowest: false,
      is_highest: false,
      difference_from_lowest_inr: 400.0,
      difference_from_lowest_pct: 8.16,
      overlaps_lowest_interval: true,
    },
    {
      days_left: 35,
      estimated_fare: 5800.0,
      lower_bound: 3928.85,
      upper_bound: 7671.15,
      interval_nominal_coverage: 0.8,
      interval_empirical_coverage_pct: 81.92,
      confidence: 'low',
      rank: 4,
      label: 'typical',
      is_lowest: false,
      is_highest: false,
      difference_from_lowest_inr: 900.0,
      difference_from_lowest_pct: 18.37,
      overlaps_lowest_interval: true,
    },
    {
      days_left: 7,
      estimated_fare: 6100.0,
      lower_bound: 4228.85,
      upper_bound: 7971.15,
      interval_nominal_coverage: 0.8,
      interval_empirical_coverage_pct: 81.92,
      confidence: 'low',
      rank: 5,
      label: 'typical',
      is_lowest: false,
      is_highest: false,
      difference_from_lowest_inr: 1200.0,
      difference_from_lowest_pct: 24.49,
      overlaps_lowest_interval: true,
    },
    {
      days_left: 42,
      estimated_fare: 6400.0,
      lower_bound: 4528.85,
      upper_bound: 8271.15,
      interval_nominal_coverage: 0.8,
      interval_empirical_coverage_pct: 81.92,
      confidence: 'low',
      rank: 6,
      label: 'typical',
      is_lowest: false,
      is_highest: false,
      difference_from_lowest_inr: 1500.0,
      difference_from_lowest_pct: 30.61,
      overlaps_lowest_interval: true,
    },
    {
      days_left: 49,
      estimated_fare: 6900.0,
      lower_bound: 5028.85,
      upper_bound: 8871.15,
      interval_nominal_coverage: 0.8,
      interval_empirical_coverage_pct: 81.92,
      confidence: 'low',
      rank: 7,
      label: 'typical',
      is_lowest: false,
      is_highest: false,
      difference_from_lowest_inr: 2000.0,
      difference_from_lowest_pct: 40.82,
      overlaps_lowest_interval: true,
    },
    {
      days_left: 1,
      estimated_fare: 7200.0,
      lower_bound: 5328.85,
      upper_bound: 9071.15,
      interval_nominal_coverage: 0.8,
      interval_empirical_coverage_pct: 81.92,
      confidence: 'low',
      rank: 8,
      label: 'highest',
      is_lowest: false,
      is_highest: true,
      difference_from_lowest_inr: 2300.0,
      difference_from_lowest_pct: 46.94,
      overlaps_lowest_interval: true,
    },
  ],
  summary: {
    lowest: null,
    highest: null,
    windows_compared: 8,
    span_inr: 2300.0,
    span_pct: 46.94,
    meaningful_difference: false,
    indistinguishable_from_lowest: [28, 14, 35, 7, 42, 49, 1],
    ranking_method: 'ascending model estimate; ties broken by smaller days_left',
    comparison_note:
      'The lowest estimate is at 21 days before departure, but the interval of 28, 14, 35, 7, 42, 49, 1 day(s) before departure overlaps its interval, so the ranking between them is inside the model\'s own error and no window can be called better.',
  },
  comparison_point: {
    estimated_fare: 4900.0,
    currency: 'INR',
    lower_bound: 3028.85,
    upper_bound: 6771.15,
    interval_nominal_coverage: 0.8,
    interval_empirical_coverage_pct: 81.92,
    interval_method: 'split conformal (Mondrian by cabin)',
    interval_note:
      'Bounds describe model error on the training corpus, not a guaranteed fare range and not a live quotation.',
  },
  model: {
    name: 'Random Forest',
    version: 'phase3-v1.0.0',
    family: 'bagging',
    algorithm: 'random_forest',
  },
  methodology:
    'Each window is a separate call to the same served model with identical itinerary inputs and only days_left changed.',
  limitations: [
    'Estimates come from a model trained on historical fares; they are not live airline quotations and not a forecast of future prices.',
    'The training corpus has no departure date or booking timestamp, so weekday, month, season, holiday and festival effects are not modelled — the axis is days before departure only.',
  ],
  provenance: {
    source: 'model_estimate',
    observed: false,
    model_version: 'phase3-v1.0.0',
    confidence: 'low',
    generated_at: '2026-11-20T09:00:00.000000Z',
    limitations: [
      'Estimates come from a model trained on historical fares; they are not live airline quotations and not a forecast of future prices.',
    ],
  },
  created_at: '2026-11-20T09:00:00.000000Z',
}

// The response embeds windows in both summary slots; filled after the literal so the rows stay DRY.
fareCalendarResponse.summary.lowest = fareCalendarResponse.windows[0]!
fareCalendarResponse.summary.highest = fareCalendarResponse.windows[7]!

/** Narrow-band variant: the ranking genuinely survives the model's error. */
export const fareCalendarMeaningfulResponse: FareCalendarResponse = {
  ...fareCalendarResponse,
  request_id: 'd2b5a1c8f3e04a3b9c7d4e6f80123456',
  windows: [
    {
      days_left: 28,
      estimated_fare: 3000.0,
      lower_bound: 2900.0,
      upper_bound: 3100.0,
      interval_nominal_coverage: 0.8,
      interval_empirical_coverage_pct: 81.92,
      confidence: 'high',
      rank: 1,
      label: 'lowest',
      is_lowest: true,
      is_highest: false,
      difference_from_lowest_inr: 0.0,
      difference_from_lowest_pct: 0.0,
      overlaps_lowest_interval: false,
    },
    {
      days_left: 1,
      estimated_fare: 4200.0,
      lower_bound: 4100.0,
      upper_bound: 4300.0,
      interval_nominal_coverage: 0.8,
      interval_empirical_coverage_pct: 81.92,
      confidence: 'high',
      rank: 2,
      label: 'highest',
      is_lowest: false,
      is_highest: true,
      difference_from_lowest_inr: 1200.0,
      difference_from_lowest_pct: 40.0,
      overlaps_lowest_interval: false,
    },
  ],
  summary: {
    lowest: null,
    highest: null,
    windows_compared: 2,
    span_inr: 1200.0,
    span_pct: 40.0,
    meaningful_difference: true,
    indistinguishable_from_lowest: [],
    ranking_method: 'ascending model estimate; ties broken by smaller days_left',
    comparison_note:
      'The lowest model estimate is at 28 days before departure, 40.0 % below the highest window compared, and no other window\'s interval overlaps its interval.',
  },
  comparison_point: { ...fareCalendarResponse.comparison_point!, estimated_fare: 3000.0, lower_bound: 2900.0, upper_bound: 3100.0 },
}
fareCalendarMeaningfulResponse.summary.lowest = fareCalendarMeaningfulResponse.windows[0]!
fareCalendarMeaningfulResponse.summary.highest = fareCalendarMeaningfulResponse.windows[1]!

export const historyResponse: PaginatedPredictions = {
  total: 2,
  limit: 2,
  offset: 0,
  items: [
    {
      id: 2,
      request_id: '6f47036b6a2c4913a898b740f4e3c951',
      airline: 'Vistara',
      source_city: 'Bangalore',
      destination_city: 'Kolkata',
      duration_hours: 2.5,
      stops: 1,
      days_left: 3,
      cabin: 'Business',
      predicted_fare: 48099.56,
      lower_bound: 38127.91,
      upper_bound: 58071.21,
      model_version: 'phase3-v1.0.0',
      latency_ms: 30.708,
      created_at: '2026-11-15T12:26:28.291143',
    },
    {
      id: 1,
      request_id: '9e42cea5b6e64948aa7f0b3522399ecb',
      airline: 'IndiGo',
      source_city: 'Delhi',
      destination_city: 'Mumbai',
      duration_hours: 2.17,
      stops: 0,
      days_left: 15,
      cabin: 'Economy',
      predicted_fare: 3390.58,
      lower_bound: 1519.43,
      upper_bound: 5261.73,
      model_version: 'phase3-v1.0.0',
      latency_ms: 73.689,
      created_at: '2026-11-15T12:26:28.228116',
    },
  ],
}

export const healthResponse: HealthResponse = {
  status: 'ok',
  service: 'SIH26056 Airfare Price Estimation API',
  version: '1.0.0',
  environment: 'development',
  uptime_seconds: 4.05,
  model: {
    status: 'ready',
    loaded: true,
    load_seconds: 1.358,
    version_match: true,
    version: 'phase3-v1.0.0',
    name: 'Random Forest',
    conformal_intervals: true,
  },
  database: { status: 'ok', dialect: 'sqlite', latency_ms: 0.37, required: true },
}

export const airlinesResponse: AirlinesResponse = {
  count: 6,
  airlines: ['Air India', 'AirAsia', 'Go First', 'IndiGo', 'SpiceJet', 'Vistara'],
}

export const routesResponse: RoutesResponse = {
  count: 30,
  routes: [
    { route_id: 'Delhi-Bangalore', source_city: 'Delhi', destination_city: 'Bangalore' },
    { route_id: 'Delhi-Chennai', source_city: 'Delhi', destination_city: 'Chennai' },
    { route_id: 'Delhi-Hyderabad', source_city: 'Delhi', destination_city: 'Hyderabad' },
    { route_id: 'Delhi-Kolkata', source_city: 'Delhi', destination_city: 'Kolkata' },
    { route_id: 'Delhi-Mumbai', source_city: 'Delhi', destination_city: 'Mumbai' },
  ],
}

export const cabinsResponse: CabinsResponse = {
  count: 2,
  cabins: [
    { cabin: 'Business', interval_half_width_inr: 9971.65, measured_coverage_pct: 78.39 },
    { cabin: 'Economy', interval_half_width_inr: 1871.15, measured_coverage_pct: 83.42 },
  ],
}

export const stopsResponse: StopsResponse = {
  count: 3,
  stops: ['zero', 'one', 'two_or_more'],
  note: 'Stop categories are the labels accepted by the Phase 3 inference contract.',
}

export const modelInfoResponse: ModelInfoResponse = {
  name: 'Random Forest',
  version: 'phase3-v1.0.0',
  family: 'bagging',
  target: 'price',
  selection_rule:
    'lowest validation MAE, tie-break validation RMSE; test reported but not used to choose',
  dataset: {
    name: 'Phase 2 audited feature table (public Indian domestic fares, CC0)',
    rows: 300153,
    features: 20,
    airlines: 6,
    routes: 30,
    booking_window: 'days_left 1–49 (no departure date or booking timestamp exists)',
    cabins: 'Economy (206,666 rows) · Business (93,487 rows)',
    source_note:
      'Single 2022 collection window, six Indian metros; no calendar or seasonal signal is modelled.',
  },
  numeric_features: [
    'days_left',
    'duration_minutes',
    'total_stops',
    'is_nonstop',
    'departure_hour_proxy',
    'arrival_hour_proxy',
    'departure_slot_ordinal',
    'arrival_slot_ordinal',
    'is_red_eye',
    'is_early_departure',
    'is_low_cost',
    'duration_per_stop',
    'is_metro_pair',
  ],
  categorical_features: [
    'airline',
    'class',
    'source_city',
    'destination_city',
    'route_id',
    'departure_slot',
    'arrival_slot',
  ],
  metrics: {
    validation: {
      n: 45004,
      mae: 2773.1972,
      rmse: 5270.3738,
      r2: 0.948543,
      mdape_pct: 12.0289,
      p90_abs_error: 7634.734,
      bias_mean_error: -442.7263,
    },
    test: {
      n: 45033,
      mae: 2613.2787,
      rmse: 4739.3159,
      r2: 0.953121,
      mdape_pct: 11.7669,
      p90_abs_error: 7186.82,
      bias_mean_error: 297.7814,
    },
  },
  interval: {
    method: 'split conformal, absolute residuals, Mondrian-calibrated by cabin',
    nominal_coverage: 0.8,
    empirical_coverage_pct: 81.92,
    half_width_by_cabin: { Business: 9971.65, Economy: 1871.15 },
    coverage_by_cabin: {
      Business: {
        n: 13426,
        half_width_inr: 9971.65,
        coverage_pct: 78.39,
        global_width_coverage_pct: 43.92,
        mean_width_inr: 19943.3,
      },
      Economy: {
        n: 31607,
        half_width_inr: 1871.15,
        coverage_pct: 83.42,
        global_width_coverage_pct: 94.4,
        mean_width_inr: 3740.59,
      },
    },
    caveat: 'an interval expresses model error on this corpus, not a guaranteed airfare range',
  },
  limitations: [
    'No departure date in the source corpus: no calendar/seasonal effects, no chronological validation.',
    'No booking timestamp: days_left is used exactly as published.',
    'Group-disjoint but not time-based evaluation; no forward-in-time generalisation is claimed.',
    'Single market (6 Indian metros) and a single 2022 collection window.',
    '305 itineraries show different fares at identical published conditions: an irreducible noise floor.',
  ],
  known_weaknesses: [
    'Business cabin bias +956.84 INR (n=13,426) — systematic over-prediction',
    'Hyderabad-Bangalore: test MAE 10,503.19 INR, bias +10,170.18 INR (n=1,450)',
    'Chennai-Bangalore: test MAE 5,084.27 INR, bias +870.99 INR (n=1,135)',
  ],
  compatible: true,
  warnings: ['model.n_jobs adjusted from 2 to 1 for single-row serving latency'],
}

export const errorEnvelope = {
  success: false,
  error: {
    code: 'UNKNOWN_CATEGORY',
    message: "airline='Emirates' is not a category the model was trained on",
    details: {
      field: 'airline',
      allowed: ['Air India', 'AirAsia', 'Go First', 'IndiGo', 'SpiceJet', 'Vistara'],
      count_allowed: 6,
    },
  },
  status: 'validation_error',
  request_id: '7654d90696ec4dd8b68fdb57cbc1b595',
}
