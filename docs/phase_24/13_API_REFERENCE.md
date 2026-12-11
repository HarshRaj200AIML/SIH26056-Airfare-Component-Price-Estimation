# Phase 24 — API reference (read-only research endpoints)

Prefix: `/api/v1/model-research`. All endpoints are `GET`, read recorded evidence only, and never load a
model artifact, fit anything or write anything. Responses describe candidates as `experimental_not_active`
and state that no promotion happened.

Source: `backend/app/api/routes/model_research.py`, `backend/app/services/model_research_service.py`,
`backend/app/schemas/model_research.py`.

## Error contract

| Status | Code | When |
| --- | --- | --- |
| 404 | `NOT_FOUND` | unknown `experiment_id` |
| 422 | `UNSUPPORTED_REQUEST` | unknown segment dimension |
| 503 | `RESEARCH_DATA_UNAVAILABLE` | Phase 24 evidence is missing (study not run) |

## 1. `GET /overview`

Frozen candidate, baseline, measured improvement, optimisation method, library availability, experiment
counts.

```json
{
  "success": true,
  "source": "phase_24",
  "status_active_model": "experimental_not_active",
  "promotion": "NONE — Phase 3 remains the active model; every artifact here is experimental",
  "active_model_unchanged": {"path": "...", "sha256": "da384bc6...", "bytes": 8153468, "unchanged": true},
  "frozen": {"experiment_id": "...", "model_label": "Random Forest (max_samples_0.7)",
             "model_family": "random_forest", "validation": {...}, "test": {...}},
  "baseline": {"experiment_id": "p24_baseline_...", "validation": {...}, "test": {...}},
  "improvement": {"validation_mae_delta_inr": -13.6425, "validation_mae_pct": 0.492,
                  "test_mae_delta_inr": -8.4407, "test_mae_pct": 0.323, "note": "..."},
  "optional_libraries": {"xgboost": {"available": false, "status": "NOT AVAILABLE", "reason": "..."}},
  "optimization": {"method": "deterministic bounded grid (Optuna not installed)", "...": "..."},
  "experiments_completed": 35,
  "experiments_failed": 0,
  "comparison_available": true,
  "segments_available": true,
  "hzr_business": {"phase3_reference": {...}, "baseline_test": {...}, "frozen_test": {...},
                   "business_only": {...}},
  "note": "Phase 3 Random Forest remains the active model. ..."
}
```

## 2. `GET /experiments`

Query: `stage` (`prepare|baseline|screen|final|ensemble|frozen|cv`), `family`, `status`
(`completed|failed`), `limit` (1–200, default 50), `offset`.

Returns `{success, total, limit, offset, items[]}` where each item is
`{experiment_id, candidate_id, model_family, stage, status, val_mae, test_mae, fit_seconds,
artifact_saved}`. Screening fits report `artifact_saved: false`.

## 3. `GET /experiments/{experiment_id}`

One item plus its `comparison_row` (from `comparison.csv`) and `rank_movement` (screening rank vs finalist
MAE). 404 for an unknown id.

## 4. `GET /comparison`

Query: `stage`, `family`. Returns `{count, columns[], rows[]}` copied from
`artifacts/phase_24/comparison.csv` (35 rows: 1 baseline, 24 screening, 8 finalist, 1 ensemble,
1 frozen). `ranking_rule` states the validation-only rule. Numeric CSV values are returned as JSON numbers.

## 5. `GET /segments`

Query: `dimension` (`airline|destination|route|source|cabin|days_left_group|duration_group|price_band`),
`limit` (1–200), `offset`. Returns the frozen candidate's test-split segments with
`{group, n, sufficient_sample, mae, rmse, bias, mape_pct, p90_abs_error, median_actual, median_predicted}`
plus `available_dimensions`.

## 6. `GET /leaderboard`

Full evidence bundle: `frozen`, `baseline`, `improvement`, `ranking`, `rank_movement`, `optimization`,
`optional_libraries`, `hzr_business`, `artifacts` and the same `promotion` / `status_active_model` statement.

## Notes

* The router is registered in `backend/app/main.py`, tagged `model-research`, and included in the rate-limit
  prefix list. `ModelResearchService` is created in the lifespan and pointed at
  `settings.phase24_artifacts_dir` (default `artifacts/phase_24`).
* No endpoint accepts a body, so there is no upload, write or training surface.
* CSV cells are coerced before serialisation: an empty cell becomes JSON `null` (not `""`) and the strings
  `True` / `False` become JSON booleans. Text columns are copied verbatim, so `rank`, `stage` and
  `model_family` stay strings. This matters for `test_mae`, which is empty for every candidate that was never
  test-evaluated; clients can therefore use a `null` check instead of a string comparison.
* Responses are cacheable only because the evidence is static; no personal data is involved.
