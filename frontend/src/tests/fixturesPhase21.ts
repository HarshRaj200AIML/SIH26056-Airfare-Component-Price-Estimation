/** Recorded Phase 20 dashboard responses used only as frontend test doubles. */
/* eslint-disable */
import type { EvaluationAirlineResponse, EvaluationCabinResponse, EvaluationComparison, EvaluationExperiments, EvaluationLimitations, EvaluationModels, EvaluationOverview, EvaluationResidual, EvaluationRouteResponse } from '../lib/api/types'

export const phase21Overview: EvaluationOverview = {
  "success": true,
  "source": "phase_20",
  "active_model": {
    "key": "original_random_forest",
    "name": "Original Random Forest",
    "algorithm": "RandomForestRegressor",
    "status": "active",
    "approved": true,
    "cv_mae": 2729.947,
    "cv_mae_std": 50.3496,
    "validation_mae": 2773.1972,
    "validation_rmse": 5270.3738,
    "test_mae": 2613.2787,
    "test_rmse": 4739.3159,
    "test_r2": 0.953121,
    "test_mdape_pct": 11.7669,
    "test_p90_abs_error": 7186.82,
    "test_bias": 297.7814,
    "fit_seconds": 102.5,
    "artifact_bytes": 8153468,
    "canonical_prediction": 3390.58
  },
  "best_test_candidate": {
    "key": "hist_gradient_boosting",
    "name": "HistGradientBoosting",
    "algorithm": "HistGradientBoostingRegressor",
    "status": "experimental",
    "approved": false,
    "cv_mae": 2734.5806,
    "cv_mae_std": 26.5405,
    "validation_mae": 2773.0754,
    "validation_rmse": 5155.5568,
    "test_mae": 2581.3181,
    "test_rmse": 4566.7847,
    "test_r2": 0.956472,
    "test_mdape_pct": 13.2325,
    "test_p90_abs_error": 7507.6872,
    "test_bias": 368.45,
    "fit_seconds": 9.32,
    "artifact_bytes": 887302,
    "canonical_prediction": 5106.7
  },
  "active_statement": "Original Random Forest is the currently active model.",
  "hgb_statement": "HistGradientBoosting achieved better aggregate test metrics but was not approved because performance improvements were inconsistent across important segments.",
  "approved_model_key": "original_random_forest",
  "evaluated_model_count": 5,
  "candidate_count": 4,
  "experimental_candidate_count": 4,
  "selection": {
    "selected": "original_random_forest",
    "retain_original": true,
    "rationale": "No candidate met every pre-registered eligibility guard; the original Phase 3 model is retained as the comparison winner.",
    "baseline": {
      "cv_mae_mean": 2729.947,
      "cv_mae_std": 50.3496,
      "train_mae": 2056.4723,
      "validation_mae": 2773.1972,
      "validation_rmse": 5270.3738,
      "validation_r2": 0.948543,
      "train_validation_gap_mae": 716.7249
    },
    "guards": [
      {
        "key": "validation_improvement",
        "label": "Validation MAE improvement",
        "threshold": "≥ 0.25%",
        "passed": false,
        "evidence": "Best candidate: +0.0702% vs baseline"
      },
      {
        "key": "cv_delta",
        "label": "CV MAE delta",
        "threshold": "≤ 0.5% worse",
        "passed": true,
        "evidence": "Best candidate: +0.1697% vs baseline"
      },
      {
        "key": "validation_rmse",
        "label": "Validation RMSE regression",
        "threshold": "≤ 2.0% worse",
        "passed": true,
        "evidence": "Best candidate: -4.0976% vs baseline"
      },
      {
        "key": "generalisation_gap",
        "label": "Train–validation gap",
        "threshold": "≤ 2.0× baseline",
        "passed": true,
        "evidence": "Best candidate: 0.6034× baseline"
      }
    ],
    "candidates": [
      {
        "model": "rf_tuned",
        "validation_mae": 2863.1521,
        "validation_rmse": 5392.0553,
        "validation_r2": 0.94614,
        "cv_mae_mean": 2776.1841,
        "cv_mae_std": 41.0346,
        "train_validation_gap_mae": 782.7262999999998,
        "val_improvement_pct": -3.2437,
        "cv_delta_pct": 1.6937,
        "rmse_delta_pct": 2.3088,
        "gap_ratio": 1.0921,
        "eligible": false
      },
      {
        "model": "extra_trees",
        "validation_mae": 2897.0003,
        "validation_rmse": 5463.3142,
        "validation_r2": 0.944707,
        "cv_mae_mean": 2825.0959,
        "cv_mae_std": 14.355,
        "train_validation_gap_mae": 749.1364000000003,
        "val_improvement_pct": -4.4643,
        "cv_delta_pct": 3.4854,
        "rmse_delta_pct": 3.6608,
        "gap_ratio": 1.0452,
        "eligible": false
      },
      {
        "model": "gradient_boosting",
        "validation_mae": 2771.251,
        "validation_rmse": 5054.4163,
        "validation_r2": 0.952674,
        "cv_mae_mean": 2783.5565,
        "cv_mae_std": 40.0211,
        "train_validation_gap_mae": 432.50670000000036,
        "val_improvement_pct": 0.0702,
        "cv_delta_pct": 1.9638,
        "rmse_delta_pct": -4.0976,
        "gap_ratio": 0.6034,
        "eligible": false
      },
      {
        "model": "hist_gradient_boosting",
        "validation_mae": 2773.0754,
        "validation_rmse": 5155.5568,
        "validation_r2": 0.950761,
        "cv_mae_mean": 2734.5806,
        "cv_mae_std": 26.5405,
        "train_validation_gap_mae": 858.2941000000001,
        "val_improvement_pct": 0.0044,
        "cv_delta_pct": 0.1697,
        "rmse_delta_pct": -2.1785,
        "gap_ratio": 1.1975,
        "eligible": false
      }
    ],
    "rule": {
      "primary": "lowest validation MAE",
      "tie_break": "validation RMSE",
      "minimum_validation_improvement_pct": 0.25,
      "maximum_cv_delta_pct": 0.5,
      "maximum_validation_rmse_regression_pct": 2.0,
      "maximum_train_validation_gap_ratio": 2.0
    },
    "test_split_used": false
  },
  "note": "Read-only view of recorded Phase 20 evidence. No model is loaded or retrained for this response."
}

export const phase21Models: EvaluationModels = {
  "success": true,
  "source": "phase_20",
  "count": 5,
  "models": [
    {
      "key": "original_random_forest",
      "name": "Original Random Forest",
      "algorithm": "RandomForestRegressor",
      "status": "active",
      "approved": true,
      "cv_mae": 2729.947,
      "cv_mae_std": 50.3496,
      "validation_mae": 2773.1972,
      "validation_rmse": 5270.3738,
      "test_mae": 2613.2787,
      "test_rmse": 4739.3159,
      "test_r2": 0.953121,
      "test_mdape_pct": 11.7669,
      "test_p90_abs_error": 7186.82,
      "test_bias": 297.7814,
      "fit_seconds": 102.5,
      "artifact_bytes": 8153468,
      "canonical_prediction": 3390.58
    },
    {
      "key": "rf_tuned",
      "name": "Tuned Random Forest",
      "algorithm": "RandomForestRegressor",
      "status": "experimental",
      "approved": false,
      "cv_mae": 2776.1841,
      "cv_mae_std": 41.0346,
      "validation_mae": 2863.1521,
      "validation_rmse": 5392.0553,
      "test_mae": 2690.2909,
      "test_rmse": 4828.0558,
      "test_r2": 0.951349,
      "test_mdape_pct": 12.2168,
      "test_p90_abs_error": 7739.8302,
      "test_bias": 286.6715,
      "fit_seconds": 345.81,
      "artifact_bytes": 14004120,
      "canonical_prediction": 2777.77
    },
    {
      "key": "extra_trees",
      "name": "Extra Trees",
      "algorithm": "ExtraTreesRegressor",
      "status": "experimental",
      "approved": false,
      "cv_mae": 2825.0959,
      "cv_mae_std": 14.355,
      "validation_mae": 2897.0003,
      "validation_rmse": 5463.3142,
      "test_mae": 2681.2669,
      "test_rmse": 4832.045,
      "test_r2": 0.951268,
      "test_mdape_pct": 12.4249,
      "test_p90_abs_error": 7556.3451,
      "test_bias": 274.698,
      "fit_seconds": 197.66,
      "artifact_bytes": 8139787,
      "canonical_prediction": 3844.09
    },
    {
      "key": "gradient_boosting",
      "name": "Gradient Boosting",
      "algorithm": "GradientBoostingRegressor",
      "status": "experimental",
      "approved": false,
      "cv_mae": 2783.5565,
      "cv_mae_std": 40.0211,
      "validation_mae": 2771.251,
      "validation_rmse": 5054.4163,
      "test_mae": 2758.9342,
      "test_rmse": 4852.9969,
      "test_r2": 0.950845,
      "test_mdape_pct": 13.6685,
      "test_p90_abs_error": 7523.4094,
      "test_bias": 409.3603,
      "fit_seconds": 101.93,
      "artifact_bytes": 326845,
      "canonical_prediction": 4800.83
    },
    {
      "key": "hist_gradient_boosting",
      "name": "HistGradientBoosting",
      "algorithm": "HistGradientBoostingRegressor",
      "status": "experimental",
      "approved": false,
      "cv_mae": 2734.5806,
      "cv_mae_std": 26.5405,
      "validation_mae": 2773.0754,
      "validation_rmse": 5155.5568,
      "test_mae": 2581.3181,
      "test_rmse": 4566.7847,
      "test_r2": 0.956472,
      "test_mdape_pct": 13.2325,
      "test_p90_abs_error": 7507.6872,
      "test_bias": 368.45,
      "fit_seconds": 9.32,
      "artifact_bytes": 887302,
      "canonical_prediction": 5106.7
    }
  ],
  "note": "Active status comes from selection.json; all four candidates remain experimental."
}

export const phase21Comparison: EvaluationComparison = {
  "success": true,
  "source": "phase_20",
  "models": [
    {
      "key": "original_random_forest",
      "name": "Original Random Forest",
      "algorithm": "RandomForestRegressor",
      "status": "active",
      "approved": true,
      "cv_mae": 2729.947,
      "cv_mae_std": 50.3496,
      "validation_mae": 2773.1972,
      "validation_rmse": 5270.3738,
      "test_mae": 2613.2787,
      "test_rmse": 4739.3159,
      "test_r2": 0.953121,
      "test_mdape_pct": 11.7669,
      "test_p90_abs_error": 7186.82,
      "test_bias": 297.7814,
      "fit_seconds": 102.5,
      "artifact_bytes": 8153468,
      "canonical_prediction": 3390.58
    },
    {
      "key": "rf_tuned",
      "name": "Tuned Random Forest",
      "algorithm": "RandomForestRegressor",
      "status": "experimental",
      "approved": false,
      "cv_mae": 2776.1841,
      "cv_mae_std": 41.0346,
      "validation_mae": 2863.1521,
      "validation_rmse": 5392.0553,
      "test_mae": 2690.2909,
      "test_rmse": 4828.0558,
      "test_r2": 0.951349,
      "test_mdape_pct": 12.2168,
      "test_p90_abs_error": 7739.8302,
      "test_bias": 286.6715,
      "fit_seconds": 345.81,
      "artifact_bytes": 14004120,
      "canonical_prediction": 2777.77
    },
    {
      "key": "extra_trees",
      "name": "Extra Trees",
      "algorithm": "ExtraTreesRegressor",
      "status": "experimental",
      "approved": false,
      "cv_mae": 2825.0959,
      "cv_mae_std": 14.355,
      "validation_mae": 2897.0003,
      "validation_rmse": 5463.3142,
      "test_mae": 2681.2669,
      "test_rmse": 4832.045,
      "test_r2": 0.951268,
      "test_mdape_pct": 12.4249,
      "test_p90_abs_error": 7556.3451,
      "test_bias": 274.698,
      "fit_seconds": 197.66,
      "artifact_bytes": 8139787,
      "canonical_prediction": 3844.09
    },
    {
      "key": "gradient_boosting",
      "name": "Gradient Boosting",
      "algorithm": "GradientBoostingRegressor",
      "status": "experimental",
      "approved": false,
      "cv_mae": 2783.5565,
      "cv_mae_std": 40.0211,
      "validation_mae": 2771.251,
      "validation_rmse": 5054.4163,
      "test_mae": 2758.9342,
      "test_rmse": 4852.9969,
      "test_r2": 0.950845,
      "test_mdape_pct": 13.6685,
      "test_p90_abs_error": 7523.4094,
      "test_bias": 409.3603,
      "fit_seconds": 101.93,
      "artifact_bytes": 326845,
      "canonical_prediction": 4800.83
    },
    {
      "key": "hist_gradient_boosting",
      "name": "HistGradientBoosting",
      "algorithm": "HistGradientBoostingRegressor",
      "status": "experimental",
      "approved": false,
      "cv_mae": 2734.5806,
      "cv_mae_std": 26.5405,
      "validation_mae": 2773.0754,
      "validation_rmse": 5155.5568,
      "test_mae": 2581.3181,
      "test_rmse": 4566.7847,
      "test_r2": 0.956472,
      "test_mdape_pct": 13.2325,
      "test_p90_abs_error": 7507.6872,
      "test_bias": 368.45,
      "fit_seconds": 9.32,
      "artifact_bytes": 887302,
      "canonical_prediction": 5106.7
    }
  ],
  "metric_definitions": [
    {
      "key": "cv_mae",
      "label": "CV MAE",
      "direction": "lower",
      "unit": "INR"
    },
    {
      "key": "validation_mae",
      "label": "Validation MAE",
      "direction": "lower",
      "unit": "INR"
    },
    {
      "key": "test_mae",
      "label": "Test MAE",
      "direction": "lower",
      "unit": "INR"
    },
    {
      "key": "test_rmse",
      "label": "Test RMSE",
      "direction": "lower",
      "unit": "INR"
    },
    {
      "key": "test_r2",
      "label": "Test R²",
      "direction": "higher",
      "unit": "ratio"
    }
  ],
  "note": "No combined score is used. Compare each metric on its own scale."
}

export const phase21Routes: EvaluationRouteResponse = {
  "success": true,
  "source": "phase_20",
  "candidate_key": "hist_gradient_boosting",
  "candidate_name": "HistGradientBoosting",
  "total": 30,
  "limit": 8,
  "offset": 0,
  "items": [
    {
      "level": "Kolkata-Chennai",
      "n": 1263,
      "baseline_mae": 1338.92,
      "baseline_rmse": 2795.75,
      "baseline_r2": 0.984544,
      "candidate_mae": 1813.85,
      "candidate_rmse": 3248.1,
      "candidate_r2": 0.979138,
      "delta_mae": 474.93,
      "delta_mae_pct": 35.4711,
      "better": "original",
      "small_sample": false,
      "warning": null,
      "is_documented_weak_segment": false
    },
    {
      "level": "Delhi-Chennai",
      "n": 1432,
      "baseline_mae": 2191.76,
      "baseline_rmse": 3741.22,
      "baseline_r2": 0.975096,
      "candidate_mae": 2609.91,
      "candidate_rmse": 4360.33,
      "candidate_r2": 0.966172,
      "delta_mae": 418.15,
      "delta_mae_pct": 19.0783,
      "better": "original",
      "small_sample": false,
      "warning": null,
      "is_documented_weak_segment": false
    },
    {
      "level": "Delhi-Hyderabad",
      "n": 1179,
      "baseline_mae": 3274.22,
      "baseline_rmse": 5283.15,
      "baseline_r2": 0.938879,
      "candidate_mae": 3766.53,
      "candidate_rmse": 5240.18,
      "candidate_r2": 0.939869,
      "delta_mae": 492.31,
      "delta_mae_pct": 15.0359,
      "better": "original",
      "small_sample": false,
      "warning": null,
      "is_documented_weak_segment": false
    },
    {
      "level": "Hyderabad-Delhi",
      "n": 1173,
      "baseline_mae": 828.46,
      "baseline_rmse": 1380.0,
      "baseline_r2": 0.943785,
      "candidate_mae": 941.31,
      "candidate_rmse": 1531.65,
      "candidate_r2": 0.930751,
      "delta_mae": 112.85,
      "delta_mae_pct": 13.6217,
      "better": "original",
      "small_sample": false,
      "warning": null,
      "is_documented_weak_segment": false
    },
    {
      "level": "Kolkata-Bangalore",
      "n": 2355,
      "baseline_mae": 3182.64,
      "baseline_rmse": 5275.6,
      "baseline_r2": 0.961609,
      "candidate_mae": 3455.3,
      "candidate_rmse": 5753.99,
      "candidate_r2": 0.954331,
      "delta_mae": 272.66,
      "delta_mae_pct": 8.5671,
      "better": "original",
      "small_sample": false,
      "warning": null,
      "is_documented_weak_segment": false
    },
    {
      "level": "Mumbai-Bangalore",
      "n": 2262,
      "baseline_mae": 1748.84,
      "baseline_rmse": 3321.86,
      "baseline_r2": 0.981681,
      "candidate_mae": 1884.28,
      "candidate_rmse": 3364.78,
      "candidate_r2": 0.981204,
      "delta_mae": 135.44,
      "delta_mae_pct": 7.7446,
      "better": "original",
      "small_sample": false,
      "warning": null,
      "is_documented_weak_segment": false
    },
    {
      "level": "Kolkata-Delhi",
      "n": 1376,
      "baseline_mae": 1383.04,
      "baseline_rmse": 2359.42,
      "baseline_r2": 0.922269,
      "candidate_mae": 1467.32,
      "candidate_rmse": 2320.29,
      "candidate_r2": 0.924826,
      "delta_mae": 84.28,
      "delta_mae_pct": 6.0938,
      "better": "original",
      "small_sample": false,
      "warning": null,
      "is_documented_weak_segment": false
    },
    {
      "level": "Hyderabad-Kolkata",
      "n": 1316,
      "baseline_mae": 1938.35,
      "baseline_rmse": 3253.0,
      "baseline_r2": 0.971426,
      "candidate_mae": 2050.69,
      "candidate_rmse": 3230.69,
      "candidate_r2": 0.971817,
      "delta_mae": 112.34,
      "delta_mae_pct": 5.7957,
      "better": "original",
      "small_sample": false,
      "warning": null,
      "is_documented_weak_segment": false
    }
  ],
  "note": "Route rows are recorded test-split segment metrics. No route is inferred or added."
}

export const phase21Airlines: EvaluationAirlineResponse = {
  "success": true,
  "source": "phase_20",
  "candidate_key": "hist_gradient_boosting",
  "candidate_name": "HistGradientBoosting",
  "total": 6,
  "limit": 8,
  "offset": 0,
  "items": [
    {
      "level": "AirAsia",
      "n": 2920,
      "baseline_mae": 1074.41,
      "baseline_rmse": 1918.18,
      "baseline_r2": 0.453177,
      "candidate_mae": 1204.86,
      "candidate_rmse": 1957.55,
      "candidate_r2": 0.430503,
      "delta_mae": 130.45,
      "delta_mae_pct": 12.1415,
      "better": "original",
      "small_sample": false,
      "warning": null
    },
    {
      "level": "SpiceJet",
      "n": 1381,
      "baseline_mae": 1325.89,
      "baseline_rmse": 2373.81,
      "baseline_r2": 0.457125,
      "candidate_mae": 1443.35,
      "candidate_rmse": 2390.67,
      "candidate_r2": 0.449385,
      "delta_mae": 117.46,
      "delta_mae_pct": 8.859,
      "better": "original",
      "small_sample": false,
      "warning": null
    },
    {
      "level": "IndiGo",
      "n": 7696,
      "baseline_mae": 1205.33,
      "baseline_rmse": 2027.7,
      "baseline_r2": 0.646155,
      "candidate_mae": 1299.64,
      "candidate_rmse": 2073.71,
      "candidate_r2": 0.629914,
      "delta_mae": 94.31,
      "delta_mae_pct": 7.8244,
      "better": "original",
      "small_sample": false,
      "warning": null
    },
    {
      "level": "Go First",
      "n": 3314,
      "baseline_mae": 1253.92,
      "baseline_rmse": 1949.99,
      "baseline_r2": 0.488871,
      "candidate_mae": 1281.46,
      "candidate_rmse": 1950.47,
      "candidate_r2": 0.488618,
      "delta_mae": 27.54,
      "delta_mae_pct": 2.1963,
      "better": "original",
      "small_sample": false,
      "warning": null
    },
    {
      "level": "Vistara",
      "n": 17286,
      "baseline_mae": 3861.21,
      "baseline_rmse": 6382.2,
      "baseline_r2": 0.936017,
      "candidate_mae": 3793.61,
      "candidate_rmse": 6183.87,
      "candidate_r2": 0.939932,
      "delta_mae": -67.6,
      "delta_mae_pct": -1.7507,
      "better": "candidate",
      "small_sample": false,
      "warning": null
    },
    {
      "level": "Air India",
      "n": 12436,
      "baseline_mae": 2616.51,
      "baseline_rmse": 4435.13,
      "baseline_r2": 0.952046,
      "candidate_mae": 2485.36,
      "candidate_rmse": 4142.27,
      "candidate_r2": 0.95817,
      "delta_mae": -131.15,
      "delta_mae_pct": -5.0124,
      "better": "candidate",
      "small_sample": false,
      "warning": null
    }
  ],
  "note": "Airline rows describe model error on the test split, not airline pricing behaviour."
}

export const phase21Cabins: EvaluationCabinResponse = {
  "success": true,
  "source": "phase_20",
  "candidate_key": "hist_gradient_boosting",
  "candidate_name": "HistGradientBoosting",
  "total": 2,
  "limit": 20,
  "offset": 0,
  "items": [
    {
      "level": "Business",
      "n": 13426,
      "baseline_mae": 5931.71,
      "baseline_rmse": 8137.89,
      "baseline_r2": 0.607913,
      "candidate_mae": 5691.6,
      "candidate_rmse": 7785.64,
      "candidate_r2": 0.641121,
      "delta_mae": -240.11,
      "delta_mae_pct": -4.0479,
      "better": "candidate",
      "small_sample": false
    },
    {
      "level": "Economy",
      "n": 31607,
      "baseline_mae": 1203.68,
      "baseline_rmse": 1967.49,
      "baseline_r2": 0.72719,
      "candidate_mae": 1260.13,
      "candidate_rmse": 1991.49,
      "candidate_r2": 0.720494,
      "delta_mae": 56.45,
      "delta_mae_pct": 4.6898,
      "better": "original",
      "small_sample": false
    }
  ],
  "economy_regression_pct": 4.6898,
  "note": "Cabin R² is omitted where the segment is too small or the target has zero variance."
}

export const phase21Residuals: EvaluationResidual = {
  "success": true,
  "source": "phase_20",
  "test_rows": 45033,
  "by_model": {
    "original_random_forest": {
      "n": 45033,
      "mae": 2613.2787,
      "rmse": 4739.3159,
      "r2": 0.953121,
      "mape_pct": 17.6457,
      "mdape_pct": 11.7669,
      "p90_abs_error": 7186.82,
      "bias_mean_error": 297.7814,
      "median_absolute_error": 1098.3967,
      "explained_variance": 0.953306,
      "abs_error_p50": 1098.4,
      "abs_error_p75": 2705.44,
      "abs_error_p95": 12008.63,
      "abs_error_p99": 16985.34,
      "abs_error_max": 52268.02,
      "underprediction_pct": 41.0566,
      "overprediction_pct": 58.9434,
      "residual_std": 4729.9515,
      "residual_skew": -0.24133,
      "residual_kurtosis": 9.202046,
      "prediction_min": 1190.09,
      "prediction_max": 89029.41,
      "prediction_mean": 20001.77,
      "actual_mean": 19703.99
    },
    "rf_tuned": {
      "n": 45033,
      "mae": 2690.2909,
      "rmse": 4828.0558,
      "r2": 0.951349,
      "mape_pct": 17.6088,
      "mdape_pct": 12.2168,
      "p90_abs_error": 7739.8302,
      "bias_mean_error": 286.6715,
      "median_absolute_error": 1095.2446,
      "explained_variance": 0.95152,
      "abs_error_p50": 1095.24,
      "abs_error_p75": 2944.41,
      "abs_error_p95": 11972.66,
      "abs_error_p99": 16522.51,
      "abs_error_max": 52499.77,
      "underprediction_pct": 40.9633,
      "overprediction_pct": 59.0367,
      "residual_std": 4819.5376,
      "residual_skew": -0.284223,
      "residual_kurtosis": 8.341651,
      "prediction_min": 1111.89,
      "prediction_max": 91068.83,
      "prediction_mean": 19990.66,
      "actual_mean": 19703.99
    },
    "extra_trees": {
      "n": 45033,
      "mae": 2681.2669,
      "rmse": 4832.045,
      "r2": 0.951268,
      "mape_pct": 18.1079,
      "mdape_pct": 12.4249,
      "p90_abs_error": 7556.3451,
      "bias_mean_error": 274.698,
      "median_absolute_error": 1117.504,
      "explained_variance": 0.951426,
      "abs_error_p50": 1117.5,
      "abs_error_p75": 2917.38,
      "abs_error_p95": 12325.56,
      "abs_error_p99": 16808.38,
      "abs_error_max": 56413.0,
      "underprediction_pct": 40.7745,
      "overprediction_pct": 59.2255,
      "residual_std": 4824.2305,
      "residual_skew": -0.44573,
      "residual_kurtosis": 9.346803,
      "prediction_min": 1268.0,
      "prediction_max": 90125.94,
      "prediction_mean": 19978.68,
      "actual_mean": 19703.99
    },
    "gradient_boosting": {
      "n": 45033,
      "mae": 2758.9342,
      "rmse": 4852.9969,
      "r2": 0.950845,
      "mape_pct": 19.2016,
      "mdape_pct": 13.6685,
      "p90_abs_error": 7523.4094,
      "bias_mean_error": 409.3603,
      "median_absolute_error": 1233.2555,
      "explained_variance": 0.951195,
      "abs_error_p50": 1233.26,
      "abs_error_p75": 2999.36,
      "abs_error_p95": 11882.91,
      "abs_error_p99": 18853.93,
      "abs_error_max": 52947.81,
      "underprediction_pct": 41.0499,
      "overprediction_pct": 58.9501,
      "residual_std": 4835.7009,
      "residual_skew": -0.022384,
      "residual_kurtosis": 8.321095,
      "prediction_min": 1024.86,
      "prediction_max": 91308.56,
      "prediction_mean": 20113.35,
      "actual_mean": 19703.99
    },
    "hist_gradient_boosting": {
      "n": 45033,
      "mae": 2581.3181,
      "rmse": 4566.7847,
      "r2": 0.956472,
      "mape_pct": 18.6292,
      "mdape_pct": 13.2325,
      "p90_abs_error": 7507.6872,
      "bias_mean_error": 368.45,
      "median_absolute_error": 1146.5375,
      "explained_variance": 0.956755,
      "abs_error_p50": 1146.54,
      "abs_error_p75": 2727.59,
      "abs_error_p95": 10799.33,
      "abs_error_p99": 17664.96,
      "abs_error_max": 53399.61,
      "underprediction_pct": 40.3304,
      "overprediction_pct": 59.6696,
      "residual_std": 4551.8971,
      "residual_skew": -0.242913,
      "residual_kurtosis": 9.260361,
      "prediction_min": 1526.66,
      "prediction_max": 87575.54,
      "prediction_mean": 20072.44,
      "actual_mean": 19703.99
    }
  },
  "error_by_actual_price_decile": [
    {
      "model": "original_random_forest",
      "actual_decile": 0,
      "n": 4511,
      "mae": 666.07,
      "bias": 614.79
    },
    {
      "model": "original_random_forest",
      "actual_decile": 1,
      "n": 4509,
      "mae": 902.22,
      "bias": 751.74
    },
    {
      "model": "original_random_forest",
      "actual_decile": 2,
      "n": 4492,
      "mae": 902.1,
      "bias": 746.82
    },
    {
      "model": "original_random_forest",
      "actual_decile": 3,
      "n": 4539,
      "mae": 803.04,
      "bias": 460.99
    },
    {
      "model": "original_random_forest",
      "actual_decile": 4,
      "n": 4516,
      "mae": 778.31,
      "bias": -169.22
    },
    {
      "model": "original_random_forest",
      "actual_decile": 5,
      "n": 4453,
      "mae": 1679.92,
      "bias": -329.24
    },
    {
      "model": "original_random_forest",
      "actual_decile": 6,
      "n": 4504,
      "mae": 2270.15,
      "bias": -1478.21
    },
    {
      "model": "original_random_forest",
      "actual_decile": 7,
      "n": 4502,
      "mae": 8256.05,
      "bias": 6468.51
    },
    {
      "model": "original_random_forest",
      "actual_decile": 8,
      "n": 4548,
      "mae": 3564.64,
      "bias": 1314.14
    },
    {
      "model": "original_random_forest",
      "actual_decile": 9,
      "n": 4459,
      "mae": 6349.59,
      "bias": -5474.3
    },
    {
      "model": "rf_tuned",
      "actual_decile": 0,
      "n": 4511,
      "mae": 613.72,
      "bias": 555.36
    },
    {
      "model": "rf_tuned",
      "actual_decile": 1,
      "n": 4509,
      "mae": 898.79,
      "bias": 712.24
    },
    {
      "model": "rf_tuned",
      "actual_decile": 2,
      "n": 4492,
      "mae": 860.22,
      "bias": 689.67
    },
    {
      "model": "rf_tuned",
      "actual_decile": 3,
      "n": 4539,
      "mae": 829.57,
      "bias": 459.41
    },
    {
      "model": "rf_tuned",
      "actual_decile": 4,
      "n": 4516,
      "mae": 831.4,
      "bias": -116.07
    },
    {
      "model": "rf_tuned",
      "actual_decile": 5,
      "n": 4453,
      "mae": 1730.73,
      "bias": -300.68
    },
    {
      "model": "rf_tuned",
      "actual_decile": 6,
      "n": 4504,
      "mae": 2289.92,
      "bias": -1444.8
    },
    {
      "model": "rf_tuned",
      "actual_decile": 7,
      "n": 4502,
      "mae": 8260.2,
      "bias": 6417.36
    },
    {
      "model": "rf_tuned",
      "actual_decile": 8,
      "n": 4548,
      "mae": 3903.03,
      "bias": 1325.04
    },
    {
      "model": "rf_tuned",
      "actual_decile": 9,
      "n": 4459,
      "mae": 6725.16,
      "bias": -5502.82
    },
    {
      "model": "extra_trees",
      "actual_decile": 0,
      "n": 4511,
      "mae": 698.24,
      "bias": 645.68
    },
    {
      "model": "extra_trees",
      "actual_decile": 1,
      "n": 4509,
      "mae": 906.69,
      "bias": 761.24
    },
    {
      "model": "extra_trees",
      "actual_decile": 2,
      "n": 4492,
      "mae": 935.55,
      "bias": 764.1
    },
    {
      "model": "extra_trees",
      "actual_decile": 3,
      "n": 4539,
      "mae": 847.34,
      "bias": 478.48
    },
    {
      "model": "extra_trees",
      "actual_decile": 4,
      "n": 4516,
      "mae": 801.55,
      "bias": -99.06
    },
    {
      "model": "extra_trees",
      "actual_decile": 5,
      "n": 4453,
      "mae": 1669.34,
      "bias": -341.3
    },
    {
      "model": "extra_trees",
      "actual_decile": 6,
      "n": 4504,
      "mae": 2336.7,
      "bias": -1567.3
    },
    {
      "model": "extra_trees",
      "actual_decile": 7,
      "n": 4502,
      "mae": 8186.36,
      "bias": 6301.26
    },
    {
      "model": "extra_trees",
      "actual_decile": 8,
      "n": 4548,
      "mae": 3820.01,
      "bias": 1232.19
    },
    {
      "model": "extra_trees",
      "actual_decile": 9,
      "n": 4459,
      "mae": 6650.07,
      "bias": -5500.07
    },
    {
      "model": "gradient_boosting",
      "actual_decile": 0,
      "n": 4511,
      "mae": 818.97,
      "bias": 730.31
    },
    {
      "model": "gradient_boosting",
      "actual_decile": 1,
      "n": 4509,
      "mae": 895.18,
      "bias": 745.86
    },
    {
      "model": "gradient_boosting",
      "actual_decile": 2,
      "n": 4492,
      "mae": 975.96,
      "bias": 746.41
    },
    {
      "model": "gradient_boosting",
      "actual_decile": 3,
      "n": 4539,
      "mae": 929.68,
      "bias": 444.29
    },
    {
      "model": "gradient_boosting",
      "actual_decile": 4,
      "n": 4516,
      "mae": 891.85,
      "bias": -72.33
    },
    {
      "model": "gradient_boosting",
      "actual_decile": 5,
      "n": 4453,
      "mae": 1645.17,
      "bias": -209.73
    },
    {
      "model": "gradient_boosting",
      "actual_decile": 6,
      "n": 4504,
      "mae": 2376.27,
      "bias": -1429.63
    },
    {
      "model": "gradient_boosting",
      "actual_decile": 7,
      "n": 4502,
      "mae": 8701.01,
      "bias": 6856.38
    },
    {
      "model": "gradient_boosting",
      "actual_decile": 8,
      "n": 4548,
      "mae": 3902.68,
      "bias": 1931.62
    },
    {
      "model": "gradient_boosting",
      "actual_decile": 9,
      "n": 4459,
      "mae": 6488.21,
      "bias": -5728.88
    },
    {
      "model": "hist_gradient_boosting",
      "actual_decile": 0,
      "n": 4511,
      "mae": 844.37,
      "bias": 765.77
    },
    {
      "model": "hist_gradient_boosting",
      "actual_decile": 1,
      "n": 4509,
      "mae": 874.52,
      "bias": 738.4
    },
    {
      "model": "hist_gradient_boosting",
      "actual_decile": 2,
      "n": 4492,
      "mae": 957.47,
      "bias": 740.98
    },
    {
      "model": "hist_gradient_boosting",
      "actual_decile": 3,
      "n": 4539,
      "mae": 889.56,
      "bias": 471.96
    },
    {
      "model": "hist_gradient_boosting",
      "actual_decile": 4,
      "n": 4516,
      "mae": 813.63,
      "bias": -98.1
    },
    {
      "model": "hist_gradient_boosting",
      "actual_decile": 5,
      "n": 4453,
      "mae": 1664.6,
      "bias": -230.43
    },
    {
      "model": "hist_gradient_boosting",
      "actual_decile": 6,
      "n": 4504,
      "mae": 2353.28,
      "bias": -1438.25
    },
    {
      "model": "hist_gradient_boosting",
      "actual_decile": 7,
      "n": 4502,
      "mae": 7435.73,
      "bias": 5574.98
    },
    {
      "model": "hist_gradient_boosting",
      "actual_decile": 8,
      "n": 4548,
      "mae": 4045.37,
      "bias": 1714.81
    },
    {
      "model": "hist_gradient_boosting",
      "actual_decile": 9,
      "n": 4459,
      "mae": 5964.03,
      "bias": -4622.71
    }
  ],
  "weak_segment": [
    {
      "model": "original_random_forest",
      "n": 979,
      "mae": 15057.34,
      "rmse": 15307.2,
      "bias": 14906.73
    },
    {
      "model": "rf_tuned",
      "n": 979,
      "mae": 14411.84,
      "rmse": 14651.99,
      "bias": 14264.9
    },
    {
      "model": "extra_trees",
      "n": 979,
      "mae": 14326.09,
      "rmse": 14557.02,
      "bias": 14176.6
    },
    {
      "model": "gradient_boosting",
      "n": 979,
      "mae": 15390.06,
      "rmse": 15887.36,
      "bias": 15190.09
    },
    {
      "model": "hist_gradient_boosting",
      "n": 979,
      "mae": 12981.65,
      "rmse": 13770.06,
      "bias": 12870.59
    }
  ],
  "percentiles": [
    {
      "model": "original_random_forest",
      "p50_abs": 1098.3967,
      "p90_abs": 7186.82,
      "p95_abs": 12008.63,
      "p99_abs": 16985.34
    },
    {
      "model": "rf_tuned",
      "p50_abs": 1095.2446,
      "p90_abs": 7739.8302,
      "p95_abs": 11972.66,
      "p99_abs": 16522.51
    },
    {
      "model": "extra_trees",
      "p50_abs": 1117.504,
      "p90_abs": 7556.3451,
      "p95_abs": 12325.56,
      "p99_abs": 16808.38
    },
    {
      "model": "gradient_boosting",
      "p50_abs": 1233.2555,
      "p90_abs": 7523.4094,
      "p95_abs": 11882.91,
      "p99_abs": 18853.93
    },
    {
      "model": "hist_gradient_boosting",
      "p50_abs": 1146.5375,
      "p90_abs": 7507.6872,
      "p95_abs": 10799.33,
      "p99_abs": 17664.96
    }
  ],
  "histogram_available": false,
  "histogram_reason": "Phase 20 saved aggregate residual metrics and price-decile errors, not per-row residuals. A genuine histogram would require re-running the test predictions, which this read-only dashboard does not do.",
  "actual_vs_predicted_available": false,
  "actual_vs_predicted_reason": "Per-row actual and predicted values were not persisted in the Phase 20 evidence, so this chart cannot be drawn without fabricating data.",
  "note": "Positive residual = prediction above actual (over-prediction)."
}

export const phase21Experiments: EvaluationExperiments = {
  "success": true,
  "source": "phase_20",
  "experiments": [
    {
      "model_key": "original_random_forest",
      "name": "Original Random Forest",
      "status": "active",
      "algorithm": "RandomForestRegressor",
      "training_configuration": {
        "bootstrap": true,
        "ccp_alpha": 0.0,
        "criterion": "squared_error",
        "max_depth": 12,
        "max_features": 0.4,
        "max_leaf_nodes": null,
        "max_samples": null,
        "min_impurity_decrease": 0.0,
        "min_samples_leaf": 2,
        "min_samples_split": 2,
        "min_weight_fraction_leaf": 0.0,
        "monotonic_cst": null,
        "n_estimators": 100,
        "n_jobs": 2,
        "oob_score": false,
        "random_state": 42,
        "verbose": 0,
        "warm_start": false
      },
      "search": null,
      "cv_strategy": "GroupKFold(3) by itinerary_group_id",
      "random_seed": 42,
      "training_seconds": 102.5,
      "search_seconds": null,
      "cv_seconds": null,
      "artifact_bytes": 8153468,
      "predict_ms_per_1000_rows": 49.4654,
      "test_mae": 2613.2787,
      "test_rmse": 4739.3159,
      "test_r2": 0.953121,
      "result": "Active model approved by Phase 20 selection"
    },
    {
      "model_key": "rf_tuned",
      "name": "Tuned Random Forest",
      "status": "experimental",
      "algorithm": "RandomForestRegressor",
      "training_configuration": {
        "model__n_estimators": 200,
        "model__min_samples_split": 5,
        "model__min_samples_leaf": 8,
        "model__max_features": 0.7,
        "model__max_depth": 12,
        "model__bootstrap": false
      },
      "search": {
        "strategy": "RandomizedSearchCV",
        "budget": 5,
        "rows": 45000,
        "scoring": "neg_mean_absolute_error"
      },
      "cv_strategy": "GroupKFold(3) by itinerary_group_id",
      "random_seed": 42,
      "training_seconds": 345.81,
      "search_seconds": 1021.23,
      "cv_seconds": 145.89,
      "artifact_bytes": 14004120,
      "predict_ms_per_1000_rows": 66.8938,
      "test_mae": 2690.2909,
      "test_rmse": 4828.0558,
      "test_r2": 0.951349,
      "result": "Experimental — did not meet all pre-registered guards"
    },
    {
      "model_key": "extra_trees",
      "name": "Extra Trees",
      "status": "experimental",
      "algorithm": "ExtraTreesRegressor",
      "training_configuration": {
        "model__n_estimators": 100,
        "model__min_samples_leaf": 8,
        "model__max_features": 0.7,
        "model__max_depth": 12
      },
      "search": {
        "strategy": "RandomizedSearchCV",
        "budget": 3,
        "rows": 45000,
        "scoring": "neg_mean_absolute_error"
      },
      "cv_strategy": "GroupKFold(3) by itinerary_group_id",
      "random_seed": 42,
      "training_seconds": 197.66,
      "search_seconds": 154.07,
      "cv_seconds": 84.21,
      "artifact_bytes": 8139787,
      "predict_ms_per_1000_rows": 45.8561,
      "test_mae": 2681.2669,
      "test_rmse": 4832.045,
      "test_r2": 0.951268,
      "result": "Experimental — did not meet all pre-registered guards"
    },
    {
      "model_key": "gradient_boosting",
      "name": "Gradient Boosting",
      "status": "experimental",
      "algorithm": "GradientBoostingRegressor",
      "training_configuration": {
        "model__subsample": 1.0,
        "model__n_estimators": 200,
        "model__min_samples_leaf": 2,
        "model__max_depth": 5,
        "model__learning_rate": 0.05
      },
      "search": {
        "strategy": "RandomizedSearchCV",
        "budget": 3,
        "rows": 45000,
        "scoring": "neg_mean_absolute_error"
      },
      "cv_strategy": "GroupKFold(3) by itinerary_group_id",
      "random_seed": 42,
      "training_seconds": 101.93,
      "search_seconds": 110.31,
      "cv_seconds": 62.05,
      "artifact_bytes": 326845,
      "predict_ms_per_1000_rows": 18.614,
      "test_mae": 2758.9342,
      "test_rmse": 4852.9969,
      "test_r2": 0.950845,
      "result": "Experimental — did not meet all pre-registered guards"
    },
    {
      "model_key": "hist_gradient_boosting",
      "name": "HistGradientBoosting",
      "status": "experimental",
      "algorithm": "HistGradientBoostingRegressor",
      "training_configuration": {
        "model__min_samples_leaf": 50,
        "model__max_leaf_nodes": 63,
        "model__max_iter": 300,
        "model__learning_rate": 0.03,
        "model__l2_regularization": 1.0
      },
      "search": {
        "strategy": "RandomizedSearchCV",
        "budget": 8,
        "rows": 60000,
        "scoring": "neg_mean_absolute_error"
      },
      "cv_strategy": "GroupKFold(3) by itinerary_group_id",
      "random_seed": 42,
      "training_seconds": 9.32,
      "search_seconds": 123.77,
      "cv_seconds": 11.72,
      "artifact_bytes": 887302,
      "predict_ms_per_1000_rows": 16.7891,
      "test_mae": 2581.3181,
      "test_rmse": 4566.7847,
      "test_r2": 0.956472,
      "result": "Experimental — did not meet all pre-registered guards"
    }
  ],
  "note": "Recorded Phase 20 experiments (2026-11-28). This is not live training history; no request runs training."
}

export const phase21Limitations: EvaluationLimitations = {
  "success": true,
  "source": "phase_20",
  "dataset": {
    "rows": 300153,
    "raw_columns": 12,
    "model_features": 20,
    "transformed_columns": 75,
    "test_rows": 45033,
    "split": "group_random",
    "split_counts": {
      "train": 210116,
      "validation": 45004,
      "test": 45033
    },
    "group_overlap": {
      "train_validation": 0,
      "train_test": 0,
      "validation_test": 0
    },
    "fingerprint": "e0b9bf138950f6b22e5faf446f2327ff883378e6098225af6ffe5c64bcacd35b",
    "missing_cells": 0,
    "duplicate_rows": 0
  },
  "evaluation": {
    "test_set_used_for_selection": false,
    "test_rows_used_in_training": 0,
    "cv_strategy": "GroupKFold(3) by itinerary_group_id",
    "selection_rule": {
      "primary": "lowest validation MAE",
      "tie_break": "validation RMSE",
      "minimum_validation_improvement_pct": 0.25,
      "maximum_cv_delta_pct": 0.5,
      "maximum_validation_rmse_regression_pct": 2.0,
      "maximum_train_validation_gap_ratio": 2.0
    },
    "active_model": "original_random_forest",
    "candidate_count": 4
  },
  "limitations": [
    "The source corpus has no per-row departure date, so no weekday, month, season, holiday or festival effect is modelled.",
    "days_left is the published booking window, not a real calendar date and not a booking timestamp.",
    "The dashboard reports historical model estimates only; it has no live airline prices, inventory or availability.",
    "Test metrics describe one group-disjoint holdout split and do not guarantee future fare accuracy.",
    "Segment metrics with small samples are less reliable; this evidence set has a minimum segment size of 485 test rows.",
    "The Hyderabad–Bangalore Business segment is materially weak for every evaluated model.",
    "HistGradientBoosting is experimental: better aggregate test MAE/RMSE/R² did not survive the pre-registered validation, CV and robustness checks.",
    "No PostgreSQL, Redis, Docker or Caddy service is involved in this read-only dashboard."
  ],
  "source_references": [
    "Phase 20 model comparison table",
    "Phase 20 segment metrics table",
    "Phase 20 selection record",
    "Phase 20 test-result record",
    "Phase 20 residual record",
    "Phase 20 performance benchmark",
    "Phase 20 dataset audit"
  ],
  "note": "These are recorded limitations, not live operational guarantees."
}
