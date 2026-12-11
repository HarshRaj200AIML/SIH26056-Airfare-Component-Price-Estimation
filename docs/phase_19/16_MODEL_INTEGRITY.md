# Phase 19 — Model Integrity

## Artifact

| Property | Value |
|---|---|
| Path | `models/phase3/best_model.joblib` |
| Size | 8,153,468 bytes |
| SHA-256 | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` |
| Model version | `phase3-v1.0.0` |
| Family / algorithm | bagging / random_forest |
| File mtime | 2026-11-22 12:22:27 +05:30 (unchanged during Phase 19) |

The hash matches the pre-Phase 19 baseline and the expected value in the Phase 19 acceptance
verification.

## Canonical prediction recheck (live API)

| Field | Value |
|---|---|
| Itinerary | IndiGo, Delhi → Mumbai, 2.17 h, non-stop, 15 days left, Economy |
| Estimated fare | ₹3,390.58 |
| Lower bound | ₹1,519.43 |
| Upper bound | ₹5,261.73 |
| Nominal coverage | 0.80 |
| Empirical coverage | 81.92% |
| Interval method | split conformal (Mondrian by cabin) |

All three point values match the baseline to the paisa.

## Explanation integrity

- Baseline: ₹21,047.50 (same as the pre-change explanation baseline).
- Positive total: ₹944.20.
- Negative total: −₹18,601.12.
- `top_k=20` reconstruction: ₹21,047.50 − ₹17,656.92 + ₹0.00 = ₹3,390.58 (difference ₹0.00).
- Source features: 20; transformed columns: 75; SHAP 0.54.1.
- Reconciliation tolerance: 0.05 INR; status `reconciled`.

## What was not done

- No model was trained, fitted, saved, replaced or re-serialised.
- No feature was added, removed or reordered.
- No preprocessing, encoder, scaler or conformal calibration was changed.
- No model file was opened for writing.

Evidence: `evidence/model_hash.txt`, `evidence/baseline.json` (under `baseline/`),
`evidence/prediction_explanation_verification.json`.
