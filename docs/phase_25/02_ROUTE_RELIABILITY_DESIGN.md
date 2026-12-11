# Phase 25 — Route Reliability Design

## Principle

Reliability is **measured**, never estimated. Every number shown to a user or returned by the
API comes from residuals of the served Phase 3 model on recorded evaluation rows. If a slice
has no rows, the system says so; it never interpolates, borrows a neighbouring route or
invents an average.

## Package layout

```
backend/app/ml/reliability/
├── config.py       paths, sample thresholds, decision constants, write guards
├── metrics.py      segment metric calculation (MAE, RMSE, quantiles, bias, coverage)
├── calibration.py  validation-only Mondrian conformal study at 80/90/95 %
├── ood.py          training-distribution profile + per-input OOD flags
├── decisions.py    deterministic reliability category and fallback outcome
└── build.py        orchestration: load artefacts → predict → metrics → JSON artifacts
backend/scripts/phase25/run_phase25.py   CLI entry point
backend/app/services/reliability_service.py  read-only runtime views + assess()
backend/app/api/routes/reliability.py        8 read-only endpoints
backend/app/schemas/reliability.py           Pydantic contracts
```

## Data flow

```
models/phase3/best_model.joblib  ─┐
artifacts/phase_24/...joblib     ─┼─► build.py ─► predict(train/val/test)
models/phase3/conformal.json     ─┘                 │
                                                    ▼
                              metrics.metric_row per segment (8 dimensions)
                                                    │
                       calibration.py (validation residuals only)
                                                    │
                       ood.build_profile(train partition)
                                                    ▼
                      artifacts/phase_25/*.json + segments/*.json + routes.csv
                      models/phase25/calibration/conformal_v1.json
                                                    │
                                                    ▼
                    ReliabilityService (loads once, read-only) ─► API + prediction assess()
```

The build never writes into `models/phase3/`. `config.assert_isolated_path()` refuses any
write outside `artifacts/phase_25/` and `models/phase25/`.

## Evidence versioning

`EVIDENCE_VERSION = "phase25-v1.0.0"` is stamped into every artifact, every API response and
the prediction-level reliability block. Bump it whenever the evidence schema or the decision
rules change, so a client can tell it is reading stale precomputed evidence.

## Segment dimensions

| Dimension | Group key | Groups measured |
| --- | --- | --- |
| `source` | source city | 6 |
| `destination` | destination city | 6 |
| `route` | `Source-Destination` | 30 |
| `airline` | airline | 6 |
| `cabin` | cabin | 2 |
| `route_airline` | `route|airline` | 160 |
| `route_cabin` | `route|cabin` | 60 |
| `route_airline_cabin` | `route|airline|cabin` | 210 |

All eight dimensions are written to `artifacts/phase_25/segments/<dimension>.json`; the runtime
resolves from most specific to least specific (`route_airline_cabin` → `route_cabin` →
`route_airline` → `route` → `cabin`), so a prediction always shows which slice it was judged
on.

## Sample-count policy

`config.py` (all overridable by environment / constructor):

| Bucket | Rows | Meaning |
| --- | --- | --- |
| insufficient | < 30 (`PHASE25_MIN_OBSERVATIONS`) | no defensible assessment |
| limited | 30–99 | directional only, always disclosed |
| moderate | 100–499 | usable, still small |
| strong | 500+ | largest evidence class |

Rationale: 30 is the smallest count where a mean can be discussed at all without a single row
dominating; 100 is where a median and a 90th percentile become stable enough to display; 500
keeps a per-route conformal quantile from being driven by a handful of residuals. These are
operational thresholds, **not** statistical guarantees, and the UI labels every row with its
bucket.

Segments below the minimum are **flagged, never dropped**, so the absence of evidence is
visible instead of hidden.

## Read-path design

`ReliabilityService` loads the artifacts once at start-up (fast fail if missing), caches them in
memory and serves immutable dict copies. There is no retraining, no model loading beyond the
already-active Phase 3 model and no filesystem scan per request. If artifacts are missing, the
API returns `503` with `ReliabilityDataUnavailableError` and the frontend renders its
"calibration unavailable / evidence unavailable" states rather than a blank table.

## What reliability is not

- Not a probability of a correct prediction.
- Not a substitute for the point estimate or the interval.
- Not a reason to change the served route, model or fallback silently.
- Not a claim that a weak route will improve.
