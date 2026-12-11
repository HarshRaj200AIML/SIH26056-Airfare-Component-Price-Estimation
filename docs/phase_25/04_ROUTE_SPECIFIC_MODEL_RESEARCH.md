# Phase 25 — Route-Specific Model Research

Question: does this corpus justify anything other than "global model + route-level
reliability"? Evidence: `artifacts/phase_25/route_model_research.json`.

## Strategies evaluated

| # | Strategy | Status | Reason |
| --- | --- | --- | --- |
| A | Global model with route-level reliability | **ADOPTED** | the Phase 3 model serves every prediction; reliability is reported beside it, never substituted |
| B | Route-specific calibration | MEASURED, NOT ADOPTED | 29 routes ≥ 500 test rows measured; serving keeps the cabin-level Mondrian width (see below) |
| C | Route-family models | REJECTED BY DATA VOLUME | a family model would train on a small subset while the global model uses 210,116 rows; the bounded specialist experiment quantifies the cost of doing so |
| D | Cabin-specific calibration | **ADOPTED (already present)** | Phase 3 already calibrates Mondrian widths per cabin; Phase 25 re-derives and version-separates them |
| E | Route-specific models | NOT JUSTIFIED | no per-route model was trained: no route has enough rows to both fit and validate against the global model, and none beat it |

### Strategy B detail

Route-specific conformal widths were computed for the 29 routes with ≥ 500 test rows
(`route_calibration_research.json`). Mean cabin-level coverage on those routes is 81.74 %.
Per-route coverage varies widely (Hyderabad→Bangalore 32.76 % at the cabin width, i.e. the
cabin width is far too narrow there; Mumbai→Delhi 82.53 %, Mumbai→Kolkata 87.61 %). Serving a
per-route width would trade a documented, corpus-wide 81.92 % coverage for coverage that cannot
be guaranteed on routes below the row threshold, and would widen intervals on well-calibrated
routes without a validated gain. Recommendation: keep the cabin width, publish the per-route
measurement.

## The one bounded experiment

`p25_cabin_business` — a Business-cabin refit, same pipeline configuration and preprocessing,
trained only on Business rows.

| | Specialist | Global | Δ |
| --- | --- | --- | --- |
| Train rows | 66,269 | 210,116 | — |
| Validation MAE | ₹6,203.22 | ₹6,153.71 | **+₹49.52 (worse)** |
| Test MAE | ₹5,849.39 | ₹5,931.71 | −₹82.32 (better) |
| Fit time | 29.75 s | — | — |

Validation is the selection signal (the test split is only a reporting split); the specialist
did not win there, so it is **not** activated.

Artifact: `models/phase25/experiments/p25_cabin_business/model.joblib` — experimental,
separately versioned, never loaded by the serving path. Recorded in
`evidence_version.json → specialist_models`.

## Why no route-specific model was trained

`config.py` documents `SPECIALIST_MIN_TRAIN_ROWS = 5000` for a route-level experiment. The
weakest route (Hyderabad→Bangalore) has 4,901 training rows — below the threshold — so per the
design a route model was deliberately **not** trained. This is a documented avoidance, not a
failed run.

## Recommendation (verbatim from the harness)

> Retain the global Phase 3 Random Forest. Neither slice refit beat the global model on
> validation, so a route- or cabin-specific model is not justified by this evidence.

## Governance

- No promotion path exists in code: nothing in the serving layer can load `models/phase25/`.
- The active model hash is asserted during every evidence build.
- Any future promotion would require an explicit, separately reviewed change — out of scope
  for Phase 25.
