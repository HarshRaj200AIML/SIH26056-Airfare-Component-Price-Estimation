/** Phase 25 fixtures copied from the recorded build (`artifacts/phase_25`). */

import type {
  ReliabilityAssessment,
  ReliabilityCalibration,
  ReliabilityOodStatus,
  ReliabilityOverview,
  ReliabilityRouteDetail,
  ReliabilityRoutes,
} from '../lib/api/types'

const SEGMENT = {
  mae: 739.89,
  rmse: 1012.4,
  median_abs_error: 512.0,
  p90_abs_error: 1680.5,
  mean_residual: 163.76,
  median_residual: 120.4,
  underprediction_pct: 42.5,
  overprediction_pct: 57.5,
  coverage_pct: 91.94,
  mean_interval_width: 3742.18,
  bias_ratio: 0.22,
  evidence_status: 'moderate' as const,
  reliability_status: 'acceptable' as const,
  reliability_category: 'HIGH' as const,
}

export const phase25Overview: ReliabilityOverview = {
  success: true,
  evidence_version: 'phase25-v1.0.0',
  generated_utc: '2026-12-03T00:00:00+00:00',
  status_active_model: 'active_model_unchanged',
  active_model: {
    path: 'models/phase3/best_model.joblib',
    sha256: 'da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4',
    bytes: 8153468,
    version: 'phase3-v1.0.0',
    display_name: 'Random Forest',
  },
  evaluation: {
    evaluation_split: 'test',
    n: 45033,
    mae: 2613.2787,
    rmse: 4739.3159,
    median_abs_error: 1180.0,
    p90_abs_error: 6000.0,
    mean_residual: 297.78,
    coverage_pct: 81.92,
    mean_interval_width: 8571.21,
  },
  routes: {
    total: 30,
    supported: 30,
    insufficient: 0,
    limited: 0,
    weak: 4,
    weak_routes: [
      { route: 'Hyderabad-Bangalore', n: 1450, mae: 10503.1901, bias: 10170.1763 },
      { route: 'Delhi-Kolkata', n: 1804, mae: 4038.6331, bias: 30.0801 },
    ],
  },
  segments: {
    dimensions: [
      'source',
      'destination',
      'route',
      'airline',
      'cabin',
      'route_airline',
      'route_cabin',
      'route_airline_cabin',
    ],
    counts: { route: 30, route_airline_cabin: 210 },
    min_observations: 30,
    evidence_buckets: { insufficient: '<30', limited: '30-99', moderate: '100-499', strong: '500+' },
  },
  calibration: {
    available: true,
    method: 'split conformal, absolute residuals, Mondrian by cabin',
    levels: ['0.80', '0.90', '0.95'],
    default_level: '0.80',
    by_cabin: {
      Economy: { n_calibration: 31212, half_width_inr: 1871.09, coverage_pct: 83.42 },
      Business: { n_calibration: 13792, half_width_inr: 9970.41, coverage_pct: 78.39 },
    },
    overall: {
      '0.80': {
        half_width_inr: 3648.66,
        attainable: true,
        coverage: { n: 45033, coverage_pct: 81.92, mean_width_inr: 8577.0 },
      },
    },
    phase3_delta: {
      Economy: { phase3_half_width_inr: 1871.15, phase25_half_width_inr: 1871.09, delta_inr: -0.06 },
    },
  },
  ood: {
    known_airlines: 6,
    known_routes: 30,
    known_route_airline_pairs: 160,
    rare_route_airline_pairs: 18,
    unseen_route_airline_pairs: 0,
    numeric_bands: {
      duration_minutes: { p01: 50, p50: 675, p99: 1200, iqr: 345 },
      days_left: { p01: 1, p50: 26, p99: 49, iqr: 26 },
    },
  },
  hyderabad_bangalore: {
    all_cabins: { ...SEGMENT, group: 'Hyderabad-Bangalore', n: 1450, mae: 10503.1901,
      mean_residual: 10170.1763, reliability_status: 'weak', reliability_category: 'LOW' },
    business: {
      n: 979,
      mae: 15057.3366,
      mean_residual: 14906.7263,
      overprediction_pct: 97.96,
      residual_p05: 9591.9441,
      residual_p95: 17164.0854,
      coverage_pct: 7.76,
      actual_median: 38099.0,
      predicted_median: 54284.53,
    },
    phase3_reference: { mae: 10503.19, bias: 10170.18, n: 1450 },
    conclusion: [
      'The Business-only slice has n=979 with MAE 15057.34 INR and mean residual +14906.73 INR.',
      'Because the error is almost entirely positive, this is a level/bias problem for the segment.',
    ],
  },
  note: 'Reliability categories describe historical evidence for a segment. They are not probabilities and the Phase 3 model remains the active model.',
}

export const phase25Routes: ReliabilityRoutes = {
  success: true,
  total: 30,
  limit: 50,
  offset: 0,
  items: [
    {
      ...SEGMENT,
      group: 'Hyderabad-Bangalore',
      route_id: 'Hyderabad-Bangalore',
      source_city: 'Hyderabad',
      destination_city: 'Bangalore',
      n: 1450,
      mae: 10503.1901,
      rmse: 12628.6172,
      mean_residual: 10170.1763,
      coverage_pct: 32.76,
      reliability_status: 'weak',
      reliability_category: 'LOW',
    },
    {
      ...SEGMENT,
      group: 'Delhi-Mumbai',
      route_id: 'Delhi-Mumbai',
      source_city: 'Delhi',
      destination_city: 'Mumbai',
      n: 1716,
      mae: 823.5501,
      mean_residual: 150.2,
      coverage_pct: 88.4,
    },
  ],
  min_observations: 30,
  evidence_version: 'phase25-v1.0.0',
}

export const phase25RouteDetail: ReliabilityRouteDetail = {
  success: true,
  route_id: 'Hyderabad-Bangalore',
  source_city: 'Hyderabad',
  destination_city: 'Bangalore',
  overall: {
    ...SEGMENT,
    group: 'Hyderabad-Bangalore',
    n: 1450,
    mae: 10503.1901,
    mean_residual: 10170.1763,
    coverage_pct: 32.76,
    reliability_status: 'weak',
    reliability_category: 'LOW',
  },
  by_cabin: [
    {
      ...SEGMENT,
      group: 'Hyderabad-Bangalore|Business',
      n: 979,
      mae: 15057.3366,
      mean_residual: 14906.7263,
      coverage_pct: 7.76,
      reliability_status: 'weak',
      reliability_category: 'LOW',
      half_width_inr: 9970.41,
      coverage_note: 'coverage is measured over the rows of this segment',
    },
    {
      ...SEGMENT,
      group: 'Hyderabad-Bangalore|Economy',
      n: 471,
      mae: 5811.0,
      mean_residual: 3120.0,
      coverage_pct: 62.0,
      half_width_inr: 1871.09,
      coverage_note: 'coverage is measured over the rows of this segment',
    },
  ],
  by_airline: [
    { ...SEGMENT, group: 'Hyderabad-Bangalore|IndiGo', n: 400, mae: 9000.0, reliability_status: 'weak', reliability_category: 'LOW' },
  ],
  calibration: {
    available: true,
    default_level: 0.8,
    half_width_by_cabin: { Economy: 1871.09, Business: 9970.41 },
    note: 'Intervals are Mondrian-calibrated per cabin across the whole corpus; this route does not have its own validated width.',
  },
  warnings: [
    'This route is a weak segment: MAE 10503.1901 INR against a global MAE of 2613.2787 INR.',
    'The model systematically over-predicts this route by 10170.18 INR on average.',
  ],
  evidence_version: 'phase25-v1.0.0',
}

export const phase25Calibration: ReliabilityCalibration = {
  success: true,
  available: true,
  method: 'split conformal, absolute residuals, Mondrian by cabin',
  calibration_split: 'validation',
  evaluation_split: 'test',
  default_level: 0.8,
  by_cabin: [
    {
      cabin: 'Economy',
      n_calibration: 31212,
      levels: [
        { nominal: 0.8, half_width_inr: 1871.09, attainable: true, coverage_pct: 83.42, coverage_n: 31607 },
        { nominal: 0.9, half_width_inr: 3410.2, attainable: true, coverage_pct: 90.71, coverage_n: 31607 },
        { nominal: 0.95, half_width_inr: 6111.4, attainable: true, coverage_pct: 95.21, coverage_n: 31607 },
      ],
    },
    {
      cabin: 'Business',
      n_calibration: 13792,
      levels: [
        { nominal: 0.8, half_width_inr: 9970.41, attainable: true, coverage_pct: 78.39, coverage_n: 13426 },
      ],
    },
  ],
  overall: [
    { nominal: 0.8, half_width_inr: 3648.66, attainable: true, coverage_pct: 81.92, coverage_n: 45033 },
    { nominal: 0.9, half_width_inr: 7212.0, attainable: true, coverage_pct: 90.44, coverage_n: 45033 },
    { nominal: 0.95, half_width_inr: 12044.1, attainable: true, coverage_pct: 95.11, coverage_n: 45033 },
  ],
  phase3_reference: { half_width_by_cabin: { Economy: 1871.15, Business: 9971.65 } },
  phase3_comparison: {
    Economy: { phase3_half_width_inr: 1871.15, phase25_half_width_inr: 1871.09, delta_inr: -0.06 },
  },
  caveat: 'an interval expresses model error on this corpus, not a guaranteed airfare range',
  evidence_version: 'phase25-v1.0.0',
}

export const phase25OodStatus: ReliabilityOodStatus = {
  success: true,
  available: true,
  evidence_version: 'phase25-v1.0.0',
  known_airlines: 6,
  known_routes: 30,
  known_route_airline_pairs: 160,
  rare_route_airline_pairs: 18,
  numeric_bands: {
    duration_minutes: { min: 50, max: 1500, p01: 50, p50: 675, p99: 1200, iqr: 345, n: 210116 },
    days_left: { min: 1, max: 49, p01: 1, p50: 26, p99: 49, iqr: 26, n: 210116 },
  },
  thresholds: { rare_combination_min_rows: 30, high_severity_iqr: 3.0 },
  rare_examples: [{ pair: 'Air India|Delhi-Chennai', training_rows: 12 }],
  categories: {
    airline: ['Air India', 'AirAsia', 'GO_FIRST', 'IndiGo', 'SpiceJet', 'Vistara'],
    cabin: ['Business', 'Economy'],
    city: ['Bangalore', 'Chennai', 'Delhi', 'Hyderabad', 'Kolkata', 'Mumbai'],
  },
  note: 'Input OOD detection compares an itinerary with the training distribution. It is not fare anomaly detection and it does not label a rare fare as an error.',
}

export const phase25Assessment: ReliabilityAssessment = {
  evidence_version: 'phase25-v1.0.0',
  reliability_category: 'LOW',
  confidence_is_probability: false,
  evidence_status: 'strong',
  calibration_status: 'validated',
  prediction_interval: {
    level: 0.8,
    lower: 33000,
    upper: 52940,
    half_width_inr: 9970.41,
    method: 'split conformal, absolute residuals, Mondrian by cabin',
    calibration_status: 'validated',
    measured_coverage_pct: 78.39,
    source: 'served-phase3-conformal',
    note: 'Bounds describe model error on the recorded corpus, not a guaranteed airfare range.',
  },
  segment: {
    level: 'route_airline_cabin',
    group: 'Hyderabad-Bangalore|IndiGo|Business',
    n: 360,
    mae: 15057.3366,
    bias: 14906.7263,
    coverage_pct: 7.76,
    reliability_status: 'weak',
  },
  segment_hierarchy: [
    { level: 'route_airline_cabin', group: 'Hyderabad-Bangalore|IndiGo|Business', n: 360, selected: true },
    { level: 'route_cabin', group: 'Hyderabad-Bangalore|Business', n: 979, selected: false },
  ],
  route_context: {
    route: 'Hyderabad-Bangalore',
    n: 1450,
    mae: 10503.1901,
    bias: 10170.1763,
    category: 'LOW',
    weak: true,
  },
  ood: {
    flag_count: 0,
    highest_severity: 'none',
    by_kind: { invalid: 0, unseen: 0, rare: 0, unusual: 0 },
    is_ood: false,
    flags: [],
  },
  fallback: {
    outcome: 'PREDICTION_WITH_WARNING',
    serves_prediction: true,
    reason: 'LOW reliability: this segment MAE is more than 1.5x the global MAE.',
  },
  explanation: 'LOW reliability: this segment MAE is more than 1.5x the global MAE.',
  rules: [
    { rule: 'evidence_sufficient', passed: true, detail: 'n=360 against a minimum of 30' },
    { rule: 'segment_error_acceptable', passed: false, detail: 'segment MAE 15057.34 vs global 2613.28' },
  ],
}
