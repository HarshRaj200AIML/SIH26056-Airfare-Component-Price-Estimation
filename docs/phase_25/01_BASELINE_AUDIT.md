# Phase 25 — Baseline Audit

Performed before any Phase 25 code was written. Evidence: `artifacts/phase_25/baseline.json`,
`artifacts/phase_25/evidence_version.json`.

## 1. Active model

| Check | Expected | Measured | Result |
| --- | --- | --- | --- |
| Path | `models/phase3/best_model.joblib` | same | ✅ |
| SHA-256 | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` | identical | ✅ |
| Size | — | 8,153,468 bytes | recorded |
| Version | `phase3-v1.0.0` | same | ✅ |
| Load through `ModelService` | works | loaded, predicts | ✅ |
| Canonical Economy estimate | ₹3,390.58 | ₹3,390.58 | ✅ |

Because the hash matches, the build continued (a mismatch would have stopped the phase).

## 2. Recorded metrics (unchanged, re-read not re-fit)

| Split | n | MAE (₹) | RMSE (₹) | R² | MAPE | Median APE | P90 abs err |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Validation | 45,004 | 2,773.1972 | 5,270.3738 | 0.948543 | 17.10 % | 12.03 % | 7,634.73 |
| Test | 45,033 | 2,613.2787 | 4,739.3159 | 0.953121 | 17.65 % | 11.77 % | 7,186.82 |

R² 0.953121 describes explained variance on this corpus; it is **not** an accuracy figure and
is never presented as one.

## 3. Dataset and feature schema

| Item | Value |
| --- | --- |
| Raw dataset | `kaggle_flight_price_prediction_2022.csv` (24,683,279 bytes) |
| Dataset SHA-256 | `c27377aa4451d4427794523f3292dd2c2dc312f29c6d880aef4df1dcf1aaf7a3` |
| Feature-schema fingerprint | `71fbb77f881bce623620a2ba38903c3e7338f853a0605075849d619f6d0b09a2` |
| Train / validation / test rows | 210,116 / 45,004 / 45,033 |
| Prepared cache | `artifacts/phase_24/cache/prepared_phase24.joblib` (reused read-only) |

The prepared Phase 24 cache was reused so Phase 25 measures exactly the rows the served model
was evaluated on; preprocessing code and the feature schema were not touched.

## 4. Existing conformal evidence (Phase 3)

`models/phase3/conformal.json`: split conformal, absolute residuals, Mondrian by cabin,
calibrated on the validation split, 80 % nominal.

| Cabin | Half-width (₹) | Test coverage | n |
| --- | --- | --- | --- |
| Economy | 1,871.15 | 83.42 % | 31,607 |
| Business | 9,971.65 | 78.39 % | 13,426 |
| Global width | 3,644.04 | 79.35 % | 45,033 |

Phase 25 re-derives the widths from the same validation residuals and stores them separately
in `models/phase25/calibration/conformal_v1.json` (Economy ₹1,871.09, Business ₹9,970.41).
The difference (₹0.06 / ₹1.24) is a quantile-convention rounding difference, documented in
[06_CONFORMAL_CALIBRATION.md](06_CONFORMAL_CALIBRATION.md); the Phase 3 artifact is untouched
and remains the served one.

Documented Phase 3 half-widths in older notes list Business as ₹5,232.00. The actual artifact
says ₹9,971.65, and the served prediction intervals in Phase 3/24 use the cabin Mondrian
value. Phase 25 reports the artefact value (₹9,971.65 reference, ₹9,970.41 re-derived) and
notes the stale figure as a documentation discrepancy, not a code change.

## 5. Existing services and contracts inspected

- `PredictionService` — cleaning, validation, interval assembly from the Phase 3 conformal file.
- `ModelService` — single active model loader; Phase 25 reads the same in-memory model.
- SHAP / Explainable AI, Fare Calendar, Route Intelligence, Anomaly Intelligence — read to
  avoid duplicating an existing reliability or anomaly concept.
- Model Research (`/model-research`) — Phase 24 harness and candidate inventory (11 candidates,
  none promoted).
- API conventions: `/api/v1/...`, Pydantic response models, error envelope in
  `exceptions.py`, rate-limit prefixes in `main.py`, request-id middleware.
- Frontend conventions: `Card`/`CardHeader`/`Badge`/`StatCard`, `useAsync`, sidebar `NAV`,
  MSW-style test server (`src/tests/server.ts`), Vitest + Testing Library.

## 6. Test baseline before Phase 25

- Backend: 470 tests passing, 14 skipped (PostgreSQL integration, `TEST_POSTGRES_URL` unset).
- Frontend: 91 tests passing across 16 files; typecheck and production build clean.
- Playwright: no configuration, script or spec exists in the repository (see limitations).

## 7. Baseline conclusion

The artefact, metrics and canonical prediction all match the documented Phase 3 state, the
prepared dataset is available locally, and the existing interval implementation is
validation-calibrated and test-measured. Phase 25 can therefore be built as a read-only layer
on top of evidence that already exists.
