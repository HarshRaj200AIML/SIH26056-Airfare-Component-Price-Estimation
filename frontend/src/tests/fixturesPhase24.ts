/**
 * Recorded-shape payloads for the Phase 24 model-research page.
 *
 * The numbers mirror the structure of `artifacts/phase_24/leaderboard.json`; the fixture states the
 * experimental status explicitly so a test can never pass while claiming a promotion happened.
 */

const validation = {
  n: 45004,
  mae: 2771.4,
  rmse: 5268.9,
  r2: 0.948612,
  mape_pct: 17.09,
  mdape_pct: 12.01,
  p90_abs_error: 7628.4,
  bias_mean_error: -438.2,
}

const test = {
  n: 45033,
  mae: 2611.9,
  rmse: 4738.1,
  r2: 0.953142,
  mape_pct: 17.62,
  mdape_pct: 11.74,
  p90_abs_error: 7180.2,
  bias_mean_error: 295.1,
}

const baselineValidation = { ...validation, mae: 2773.1972 }
const baselineTest = { ...test, mae: 2613.2787 }

const frozen = {
  experiment_id: 'p24_frozen_random_forest_trees_200_ab12cd34',
  model_label: 'Random Forest (trees_200)',
  model_family: 'random_forest',
  validation,
  test,
}

const baseline = {
  experiment_id: 'p24_baseline_random_forest_baseline_rf_phase3_6af55980',
  model_label: 'Random Forest (Phase 3 baseline)',
  model_family: 'random_forest',
  validation: baselineValidation,
  test: baselineTest,
}

const improvement = {
  validation_mae_delta_inr: -1.7972,
  validation_mae_pct: 0.065,
  test_mae_delta_inr: -1.3787,
  test_mae_pct: 0.053,
  note: 'improvement is measured against the Phase 3 configuration re-fit in this harness',
}

const optionalLibraries = {
  xgboost: {
    available: false,
    version: null,
    reason: 'not installed in this environment (ModuleNotFoundError: No module named xgboost)',
    status: 'NOT AVAILABLE' as const,
  },
  lightgbm: {
    available: false,
    version: null,
    reason: 'not installed in this environment (ModuleNotFoundError: No module named lightgbm)',
    status: 'NOT AVAILABLE' as const,
  },
  catboost: {
    available: false,
    version: null,
    reason: 'not installed in this environment (ModuleNotFoundError: No module named catboost)',
    status: 'NOT AVAILABLE' as const,
  },
  optuna: {
    available: false,
    version: null,
    reason: 'not installed in this environment (ModuleNotFoundError: No module named optuna)',
    status: 'NOT AVAILABLE' as const,
  },
}

const optimization = {
  method: 'deterministic bounded grid (Optuna not installed)',
  grid_per_family: { random_forest: 8, extra_trees: 5, hist_gradient_boosting: 6, gradient_boosting: 5 },
  max_per_family: 8,
  screen_rows: { train: 60000, validation: 15000 },
  finalists_per_family: 2,
  ensemble_weight_step: 0.1,
}

const hzrBusiness = {
  phase3_reference: {
    route: 'Hyderabad-Bangalore',
    cabin: 'all cabins',
    mae: 10503.19,
    bias: 10170.18,
    n: 1450,
  },
  baseline_test: { group: 'Hyderabad-Bangalore', n: 1450, mae: 10503.1901, bias: 10170.1763 },
  frozen_test: { group: 'Hyderabad-Bangalore', n: 1450, mae: 10944.69, bias: 10622.1404 },
  business_only: {
    definition: 'same route, Business cabin only',
    frozen_test: { n: 979, mae: 15717.79, bias_mean_error: 15588.03 },
  },
}

export const phase24Overview = {
  success: true,
  source: 'phase_24' as const,
  generated_utc: '2026-12-02T09:10:00+00:00',
  status_active_model: 'experimental_not_active',
  promotion: 'NONE — Phase 3 remains the active model; every artifact here is experimental',
  active_model_unchanged: {
    path: 'models/phase3/best_model.joblib',
    sha256: 'da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4',
    bytes: 8153468,
    unchanged: true,
  },
  frozen,
  baseline,
  improvement,
  optional_libraries: optionalLibraries,
  optimization,
  experiments_completed: 34,
  experiments_failed: 0,
  comparison_available: true,
  segments_available: true,
  hzr_business: hzrBusiness,
  note:
    'Phase 3 Random Forest remains the active model. Every Phase 24 candidate is experimental and none ' +
    'was promoted.',
}

export const phase24Comparison = {
  success: true,
  count: 3,
  columns: [
    'experiment_id',
    'model_label',
    'model_family',
    'stage',
    'val_mae',
    'test_mae',
  ],
  rows: [
    {
      experiment_id: baseline.experiment_id,
      model_label: baseline.model_label,
      model_family: 'random_forest',
      stage: 'baseline',
      val_mae: 2773.1972,
      val_mape_pct: 17.1025,
      test_mae: 2613.2787,
      fit_seconds: 64.8,
      status: 'completed',
    },
    {
      experiment_id: 'p24_final_random_forest_trees_200_9912aa01',
      model_label: 'Random Forest (trees_200)',
      model_family: 'random_forest',
      stage: 'final',
      val_mae: 2771.4,
      val_mape_pct: 17.09,
      test_mae: null,
      fit_seconds: 88.1,
      status: 'completed',
    },
    {
      experiment_id: frozen.experiment_id,
      model_label: frozen.model_label,
      model_family: 'random_forest',
      stage: 'frozen',
      val_mae: validation.mae,
      val_mape_pct: 17.09,
      test_mae: test.mae,
      fit_seconds: 88.6,
      status: 'completed',
    },
  ],
  ranking_rule: 'lowest validation MAE, tie-break validation RMSE; test is not used to rank',
  note: 'Values are copied from the recorded Phase 24 comparison table.',
}

export const phase24Segments = {
  success: true,
  dimension: 'route',
  available_dimensions: [
    'airline',
    'destination',
    'route',
    'source',
    'cabin',
    'days_left_group',
    'duration_group',
    'price_band',
  ],
  count: 3,
  limit: 25,
  offset: 0,
  items: [
    {
      group: 'Hyderabad-Bangalore',
      n: 1450,
      sufficient_sample: true,
      mae: 10489.7,
      rmse: 15211.2,
      bias: 10096.4,
      mape_pct: 21.4,
      p90_abs_error: 22310.1,
      median_actual: 48021,
      median_predicted: 57402,
    },
    {
      group: 'Delhi-Mumbai',
      n: 2310,
      sufficient_sample: true,
      mae: 2411.5,
      rmse: 3980.2,
      bias: 120.4,
      mape_pct: 15.2,
      p90_abs_error: 6120.4,
      median_actual: 15890,
      median_predicted: 16012,
    },
    {
      group: 'Chennai-Kolkata',
      n: 42,
      sufficient_sample: false,
      mae: 3120.8,
      rmse: 4890.1,
      bias: -310.2,
      mape_pct: 18.9,
      p90_abs_error: 7410.6,
      median_actual: 16420,
      median_predicted: 16110,
    },
  ],
  note:
    'Test-split segments of the frozen candidate; segments below the minimum sample are flagged, not ' +
    'hidden.',
}

export const phase24Leaderboard = {
  success: true,
  generated_utc: '2026-12-02T09:10:00+00:00',
  status_active_model: 'experimental_not_active',
  promotion: 'NONE — Phase 3 remains the active model; every artifact here is experimental',
  frozen,
  baseline,
  improvement,
  ranking: phase24Comparison.rows,
  rank_movement: [
    {
      candidate_id: 'random_forest_trees_200',
      model_family: 'random_forest',
      screen_rank: 1,
      screen_val_mae: 2776.5292,
      final_val_mae: 2771.4,
      finalist: true,
    },
    {
      candidate_id: 'hist_gradient_boosting_base',
      model_family: 'hist_gradient_boosting',
      screen_rank: 2,
      screen_val_mae: 2840.9512,
      final_val_mae: 2788.9,
      finalist: true,
    },
  ],
  optimization,
  optional_libraries: optionalLibraries,
  hzr_business: hzrBusiness,
  artifacts: {
    comparison_csv: 'artifacts/phase_24/comparison.csv',
    segments_dir: 'artifacts/phase_24/segments',
    bias_stability_csv: 'artifacts/phase_24/bias_stability.csv',
    models_dir: 'models/phase24/experiments',
  },
  note:
    'Phase 3 Random Forest remains the active model. Every Phase 24 candidate is experimental and none ' +
    'was promoted.',
}
