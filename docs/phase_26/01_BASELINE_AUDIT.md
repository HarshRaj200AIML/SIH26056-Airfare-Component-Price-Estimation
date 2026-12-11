# 01 — Baseline audit

Performed before any Phase 26 code was written, and re-verified by the build script on every run.
Evidence: `artifacts/phase_26/baseline.json`.

## Model integrity

| Check | Value | Result |
|-------|-------|--------|
| Path | `models/phase3/best_model.joblib` | — |
| SHA-256 | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` | matches expected |
| Size | 8,153,468 bytes | matches expected |
| Estimator | `RandomForestRegressor` (`max_depth=12`, `max_features=0.4`, `min_samples_leaf=2`, `n_jobs=2`, `random_state=42`) | unchanged |
| Pipeline steps | `prep` → `model` | unchanged |
| Version | `phase3-v1.0.0` | unchanged |

The build script aborts if the hash or size differs, so a Phase 26 build can never silently run
against a changed active model.

## Canonical prediction

Input: IndiGo, Delhi → Mumbai, 2.17 h, zero stops, 15 days left, Economy.

| Field | Value |
|-------|-------|
| Predicted fare | **₹3,390.58** (expected ₹3,390.58) |
| Interval | ₹1,519.43 – ₹5,261.73 |
| Interval source | served Phase 3 conformal artifact |
| Half-width | ₹1,871.15 = Economy conformal half-width |

## Served calibration (Phase 3, unchanged)

| Cabin | Conformal half-width (INR) |
|-------|---------------------------|
| Economy | 1,871.15 |
| Business | 9,971.65 |
| Global 80 % interval | 3,644.04 |
| Recorded coverage | 81.92 % |

Phase 26 does not touch these numbers. The new research calibration is written to
`models/phase26/calibration/conformal_v1.json` and is never loaded by the API.

## Recorded test metrics

The experiments recompute the active model's metrics on the untouched test split as a control:

| Split | n | MAE (INR) | RMSE (INR) | R² |
|-------|---|-----------|------------|-----|
| Validation | 45,004 | 2,773.20 | 5,270.37 | 0.948543 |
| Test | 45,033 | **2,613.28** | **4,739.32** | **0.953121** |

R² is reported as a variance-explained regression statistic, never as "accuracy".

## Dataset and split fingerprint

| Item | Value |
|------|-------|
| File | `kaggle_flight_price_prediction_2022.csv` |
| SHA-256 | `c27377aa4451d4427794523f3292dd2c2dc312f29c6d880aef4df1dcf1aaf7a3` |
| Bytes | 24,683,279 |
| Raw / cleaned / feature rows | 300,153 / 300,153 / 300,153 |
| Rows removed in cleaning | 0 |
| Row-id SHA-256 (train) | `4729a77e8a0e30a34d9d05c5911b845f9c4a16595de4ec744cb0fa63b8a6f8a2` |
| Row-id SHA-256 (validation) | `266c9e8e5f3bc61c5536b14c28722e59c8628b4f962c23427bc59d9496b2a24b` |
| Row-id SHA-256 (test) | `711d0db90bafb7e93a2d91c062e667377cd53d2b06038eb44ae65ea63b3bf755` |
| Split strategy | group-disjoint deterministic (`group_random`, seed 42) |
| Group overlap | 0 across all split pairs |
| Chronological split | **not possible** — `split_protocol.protocol_supported = false` |

The Phase 24 metadata already records that a chronological split was requested and could not be built
because no `departure_date` column exists. Phase 26 does not reinterpret the random split as
chronological validation.

## Existing API contracts reviewed

Before adding anything, these surfaces were read and kept unchanged: prediction, advice, fare
calendar, catalog, routes, history, model evaluation, model research, reliability, data intelligence,
batch, explanations, anomalies, alerts, eco. Phase 26 adds a new read-only namespace only.

## Existing evidence reused

- Phase 24 prepared cache (features, splits, fingerprints).
- Phase 25 `segments/route.json` and `segments/airline.json` (read-only joins).
- Phase 25 served interval behaviour, re-exercised by the prediction test.

## Verdict

Baseline intact. Proceeded to Phase 26 implementation.

Continue with `02_DATASET_AND_TEMPORAL_LIMITATIONS.md`.
