/** Phase 26 fixtures: synthetic evidence shaped exactly like the API responses. */

const stats = (n: number, median: number, p25: number, p75: number) => ({
  n,
  mean: median + 500,
  median,
  min: Math.max(0, p25 - 1000),
  max: p75 + 5000,
  std: 4000,
  p25,
  p50: median,
  p75,
  p90: p75 + 2000,
  iqr: p75 - p25,
  outlier_count: 12,
  outlier_pct: 0.4,
  trimmed_n: n - 12,
  trimmed_mean: median + 400,
  trimmed_median: median,
  insufficient: n < 30,
})

const capability = {
  historical_distribution: 'supported',
  booking_window_analysis: 'supported',
  route_and_airline_comparison: 'supported',
  true_time_series_forecasting: 'NOT_SUPPORTED',
  code: 'TRUE_TIME_SERIES_FORECASTING_NOT_SUPPORTED_BY_CURRENT_DATA',
  reason: 'the corpus contains no departure date and no booking timestamp',
}

const bucket = (key: string, low: number, high: number, n: number, median: number) => ({
  bucket: key,
  label: `${low}–${high} days before departure`,
  min_days: low,
  max_days: high,
  share_pct: 10,
  ...stats(n, median, median - 800, median + 1200),
})

const curve = [
  { bucket: '0-3', median: 16572, p25: 9000, p75: 31000, n: 10201 },
  { bucket: '4-7', median: 12978, p25: 7000, p75: 26000, n: 21912 },
  { bucket: '46-60', median: 5896, p25: 4000, p75: 9000, n: 24461 },
]

export const phase26Overview = {
  evidence_version: 'phase26-v1.0.0',
  active_model: {
    path: 'models/phase3/best_model.joblib',
    sha256: 'da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4',
    bytes: 8153468,
    version: 'phase3-v1.0.0',
    estimator: 'RandomForestRegressor',
    sha256_matches: true,
  },
  dataset: {
    path: 'kaggle_flight_price_prediction_2022.csv',
    sha256: 'c27377aa4451d4427794523f3292dd2c2dc312f29c6d880aef4df1dcf1aaf7a3',
    rows: 300153,
    rows_accepted: 300153,
    rows_rejected: 0,
  },
  coverage: {
    routes: 30,
    airlines: 6,
    cabins: 2,
    days_left_min: 1,
    days_left_max: 49,
    booking_window_buckets: 7,
  },
  capability,
  note: 'Descriptive analysis of recorded fares.',
}

export const phase26Distribution = {
  overall: stats(300153, 7446, 4792, 43910),
  by_cabin: [
    { cabin: 'Economy', ...stats(186000, 6525, 4400, 12000) },
    { cabin: 'Business', ...stats(114153, 45000, 28000, 62000) },
  ],
  by_airline: [
    { airline: 'IndiGo', ...stats(90000, 6200, 4200, 9000) },
    { airline: 'Vistara', ...stats(60000, 9800, 5200, 21000) },
  ],
  by_route: [{ route: 'Delhi-Mumbai', ...stats(12000, 7000, 4800, 11500) }],
  by_stops: [
    { stops: 'Non-stop', ...stats(150000, 7000, 4700, 13000) },
    { stops: '1 stop', ...stats(120000, 8200, 5000, 16000) },
    { stops: '2+ stops', ...stats(30153, 9100, 5600, 18000) },
  ],
  by_duration: [
    { duration_bucket: '1.5–3 h', ...stats(120000, 6600, 4400, 12000) },
    { duration_bucket: '3–6 h', ...stats(100000, 8100, 5000, 16000) },
  ],
  unit: 'INR per observed itinerary',
  note: 'Distribution of recorded fares; outliers are reported, never removed.',
  applied_filter: {},
}

export const phase26Windows = {
  buckets: [
    bucket('0-3', 0, 3, 10201, 16572),
    bucket('4-7', 4, 7, 21912, 12978),
    bucket('8-14', 8, 14, 42805, 12118),
    bucket('15-21', 15, 21, 45151, 6590),
    bucket('22-30', 22, 30, 58423, 6133),
    bucket('31-45', 31, 45, 97200, 6056),
    bucket('46-60', 46, 60, 24461, 5896),
  ],
  adjacent_overlap: [
    { from: '0-3', to: '4-7', overlap: true },
    { from: '4-7', to: '8-14', overlap: true },
  ],
  observed_range: { min: 1, max: 49 },
  summary: {
    lowest_median_bucket: '46-60',
    lowest_median_inr: 5896,
    highest_median_bucket: '0-3',
    highest_median_inr: 16572,
    span_inr: 10676,
    span_pct_of_lowest: 181.07,
    corpus_median_inr: 7446,
    interpretation:
      'Recorded median fares differ between booking-window buckets. Nothing in this corpus establishes that fares rise or fall as departure approaches.',
  },
  by_cabin: [{ cabin: 'Economy', buckets: [] }],
  by_airline: [{ airline: 'IndiGo', buckets: [] }],
  unit: 'INR per observed itinerary',
  selected: null,
  applied_filter: { cabin: null, airline: null },
}

export const phase26Routes = {
  total: 2,
  limit: 50,
  offset: 0,
  sort: 'mae',
  order: 'desc',
  note: 'Recorded fares by directional route; historical medians are not current prices.',
  items: [
    {
      route_id: 'Delhi-Mumbai',
      source_city: 'Delhi',
      destination_city: 'Mumbai',
      ...stats(12000, 7000, 4800, 11500),
      cabins: [{ cabin: 'Economy', n: 11000 }],
      airlines: [{ airline: 'IndiGo', n: 8000, share_pct: 66.67 }],
      airline_count: 5,
      booking_window: curve,
      reliability: {
        category: 'HIGH',
        status: 'acceptable',
        evidence_status: 'strong',
        mae: 812.44,
        bias: 12.1,
        coverage_pct: 83.1,
        evaluation_n: 1200,
        source: 'Phase 25 test-split evaluation',
      },
      evidence_status: 'strong',
    },
    {
      route_id: 'Hyderabad-Bangalore',
      source_city: 'Hyderabad',
      destination_city: 'Bangalore',
      ...stats(900, 21000, 9000, 48000),
      cabins: [{ cabin: 'Business', n: 700 }],
      airlines: [{ airline: 'Air India', n: 500, share_pct: 55.56 }],
      airline_count: 3,
      booking_window: curve,
      reliability: {
        category: 'LOW',
        status: 'weak',
        evidence_status: 'strong',
        mae: 15057.34,
        bias: 14906.73,
        coverage_pct: 7.76,
        evaluation_n: 979,
        source: 'Phase 25 test-split evaluation',
      },
      evidence_status: 'strong',
    },
  ],
}

export const phase26Airlines = {
  total: 2,
  comparison_note:
    'Comparison labels describe the recorded fare distribution within the same cabin, never a claim that an airline is cheaper in general.',
  reference_median_by_cabin: { Economy: 6525, Business: 45000 },
  applied_filter: { cabin: null },
  items: [
    {
      airline: 'IndiGo',
      ...stats(90000, 6200, 4200, 9000),
      routes_served: 28,
      comparison: 'lower_historical_median',
      cabins: [
        { cabin: 'Economy', ...stats(88000, 6100, 4100, 8900), comparison: 'lower_historical_median' },
      ],
      booking_window: curve,
      reliability: null,
    },
    {
      airline: 'Vistara',
      ...stats(60000, 9800, 5200, 21000),
      routes_served: 24,
      comparison: 'higher_historical_median',
      cabins: [
        { cabin: 'Economy', ...stats(50000, 8900, 5000, 15000), comparison: 'higher_historical_median' },
      ],
      booking_window: curve,
      reliability: null,
    },
  ],
}

export const phase26Cabins = {
  note: 'Recorded fares by cabin; no fare is comparable across cabins.',
  items: [
    {
      cabin: 'Economy',
      ...stats(186000, 6525, 4400, 12000),
      route_count: 30,
      airline_count: 6,
      booking_window: curve,
    },
  ],
}

const reference = {
  experiment_id: 'p26_phase3_reference',
  model_name: 'Phase 3 Random Forest (reference, not refitted)',
  status: 'reference',
  status_active_model: 'active',
  family: 'random_forest',
  validation: { n: 45004, mae: 2773.1972, rmse: 4800, r2: 0.95, mean_residual: 0 },
  test: { n: 45033, mae: 2613.2787, rmse: 4739.3159, r2: 0.953121, mean_residual: 0 },
}

const experimental = {
  experiment_id: 'p26_hgb_median',
  model_name: 'HistGradientBoostingRegressor (squared error)',
  status: 'completed',
  status_active_model: 'experimental_not_active',
  family: 'hist_gradient_boosting',
  validation: { n: 45004, mae: 2780.7819, rmse: 4820, r2: 0.95, mean_residual: 0 },
  test: { n: 45033, mae: 2628.7187, rmse: 4790, r2: 0.952, mean_residual: 0 },
  validation_delta_vs_active_mae: 7.5847,
  better_than_active_on_validation: false,
  limitations: 'conditional fare model on recorded rows, not a forecast; never served',
}

export const phase26Research = {
  generated_utc: '2026-12-02T20:46:09+00:00',
  capability,
  target: 'conditional fare distribution across the booking window — not a future time-series forecast',
  why_no_time_series: [
    'no departure date column in the corpus',
    'no booking timestamp column in the corpus',
    'days_left is a booking window, not a date',
  ],
  protocol: {
    fit: 'recorded train split only',
    calibration: 'validation split only',
    reporting: 'test split, untouched',
  },
  experiments: [reference, experimental],
  calibration: {
    artifact: 'models/phase26/calibration/conformal_v1.json',
    version: 'phase26-conformal-v1',
    method: 'validation residuals, coverage measured on test',
    levels: {
      '80': { half_width_inr: 2621.14, coverage_pct: 80.77, calibration_rows: 45004, evaluation_rows: 45033 },
      '90': { half_width_inr: 7384.1, coverage_pct: 89.39, calibration_rows: 45004, evaluation_rows: 45033 },
    },
  },
  decision: {
    promoted: false,
    active_model: 'Phase 3 Random Forest',
    reason: 'promotion needs a separate approved evaluation',
  },
  active_model_note:
    'The Phase 3 Random Forest serves every prediction; no Phase 26 experiment is promoted or loaded by the API.',
}

export const phase26Limitations = {
  evidence_version: 'phase26-v1.0.0',
  capability,
  items: [
    {
      id: 'no_timestamps',
      title: 'No departure dates or booking timestamps',
      detail:
        'Current historical dataset does not contain actual booking timestamps. Calendar-based seasonal forecasting and genuine chronological fare forecasting are not available from this dataset.',
    },
    {
      id: 'days_left_is_a_window',
      title: 'days_left is a booking window',
      detail: 'days_left counts days before departure. It is not a date, weekday, month or season.',
    },
  ],
  notice:
    'Current historical dataset does not contain actual booking timestamps. Calendar-based seasonal forecasting and genuine chronological fare forecasting are not available from this dataset.',
}

export const phase26Experiments = {
  generated_utc: '2026-12-02T20:46:09+00:00',
  seed: 26,
  sample_rows: 120000,
  total: 2,
  items: [reference, experimental],
  active_model: 'Phase 3 Random Forest',
  promotion_policy: 'experimental_not_active',
}
