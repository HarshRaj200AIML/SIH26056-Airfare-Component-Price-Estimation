# Phase 25 — Route-Specific Prediction & Confidence Engine

Status: **COMPLETE WITH LIMITATIONS** (see [15_LIMITATIONS_AND_BLOCKERS.md](15_LIMITATIONS_AND_BLOCKERS.md)).

Phase 25 adds a read-only reliability and uncertainty layer around the existing airfare
estimator. It does **not** replace, retrain or promote any model. The active model is still
`models/phase3/best_model.joblib` (Random Forest, `phase3-v1.0.0`), whose SHA-256
`da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` is unchanged.

## What the phase delivers

| Area | Delivered |
| --- | --- |
| Route reliability engine | `backend/app/ml/reliability/` — segment metrics for 8 dimensions from recorded test-split residuals |
| Evidence build | `backend/scripts/phase25/run_phase25.py` → `artifacts/phase_25/` (~44 s, idempotent) |
| Conformal calibration | Validation-only Mondrian study at 80/90/95 % → `models/phase25/calibration/conformal_v1.json` |
| Confidence engine | Deterministic categories HIGH / MODERATE / LOW / INSUFFICIENT_EVIDENCE / UNSUPPORTED_INPUT |
| OOD detection | Input-vs-training-distribution flags (invalid / unseen / rare / unusual) |
| Fallback engine | Six documented outcomes with a reason for each |
| Backend API | 8 read-only endpoints under `/api/v1/reliability` |
| Prediction integration | Additive optional `reliability` block on `PredictionResponse`; never blocks the estimate |
| Frontend | `/route-reliability` dashboard + reliability panel on the results page |
| Tests | 45 Phase 25 backend tests; full suites 515 backend / 104 frontend |
| Docs & artifacts | `docs/phase_25/`, `artifacts/phase_25/`, `models/phase25/` |

## Headline measurements (from `artifacts/phase_25/`)

- Active model hash verified: `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4`
  (8,153,468 bytes), canonical Delhi→Mumbai IndiGo Economy fare ₹3,390.58 — matches the
  documented benchmark exactly.
- Test split (45,033 rows): MAE ₹2,613.2787, RMSE ₹4,739.3159, R² 0.953121.
- Reliability coverage: 30 directional routes evaluated, 30 supported, 0 insufficient,
  0 limited, 4 weak (MAE above 1.5× global).
- Served intervals (80 % nominal, cabin Mondrian): Economy ±₹1,871.09 → 83.42 % measured
  coverage (n = 31,607); Business ±₹9,970.41 → 78.39 % (n = 13,426); corpus-wide 81.92 %.
- Weakest documented segment: Hyderabad→Bangalore Business, n = 979, MAE ₹15,057.34,
  mean residual +₹14,906.73, 98.0 % over-predicted, 7.76 % interval coverage.
- Route-specific models: one bounded experiment (Business-cabin refit) was trained, was
  **not** better on validation (+₹49.52 MAE), and was not activated.

## Explicit non-goals respected

No Git command was run; nothing was deployed; no cloud resource, database server, Redis,
Docker or paid service was created or installed; no Phase 3 artifact, preprocessing step or
feature schema was modified; no Phase 24 candidate was promoted; no confidence percentage
is claimed anywhere; R² is never described as accuracy; `days_left` is never turned into a
booking timestamp or seasonal signal; no live-airfare integration is implied.

## Where to start

1. [01_BASELINE_AUDIT.md](01_BASELINE_AUDIT.md) — what was verified before writing code.
2. [02_ROUTE_RELIABILITY_DESIGN.md](02_ROUTE_RELIABILITY_DESIGN.md) — architecture and data flow.
3. [07_CONFIDENCE_ENGINE.md](07_CONFIDENCE_ENGINE.md) — the category rules.
4. [10_HYDERABAD_BANGALORE_ANALYSIS.md](10_HYDERABAD_BANGALORE_ANALYSIS.md) — the mandatory weakness investigation.
5. [16_FINAL_HANDOVER.md](16_FINAL_HANDOVER.md) — what to run and what to say about it.
