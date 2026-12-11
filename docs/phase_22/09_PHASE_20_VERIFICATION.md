# Phase 22 — 09 Phase 20 Verification (Model Optimization)

## Automated evidence

`backend/tests/test_phase20_optimization.py`: **17 passed**, exit 0.

## Artifact integrity (byte-for-byte, this run)

| Artifact | SHA-256 matches recorded Phase 20 value | Bytes match |
|---|---|---|
| `models/phase3/best_model.joblib` | yes | 8,153,468 |
| `artifacts/phase_20/models/rf_tuned.joblib` | yes | 14,004,120 |
| `artifacts/phase_20/models/extra_trees.joblib` | yes | 8,139,787 |
| `artifacts/phase_20/models/gradient_boosting.joblib` | yes | 326,845 |
| `artifacts/phase_20/models/hist_gradient_boosting.joblib` | yes | 887,302 |

Evidence: `artifacts/phase_22/evidence/model_integrity.json` (11/11 true). The comparison CSV still
hashes to `6c674c57…6d5d74` and the segment metrics to `c9a7ac88…0e53`.

## Selection decision (from `artifacts/phase_20/metadata/selection.json`)

- Rule: lowest validation MAE; guard rails on validation improvement (≥0.25%), CV delta (≤0.5%),
  RMSE regression (≤2.0%) and train/validation gap ratio (≤2.0).
- `selected: original_random_forest`, `retain_original: true`.
- Rationale: *“No candidate met every pre-registered eligibility guard; the original Phase 3 model is
  retained as the comparison winner.”*

| Candidate | Val improvement % | CV delta % | RMSE delta % | Gap ratio | Eligible |
|---|---:|---:|---:|---:|---|
| rf_tuned | −3.2437 | 1.6937 | +2.3088 | 1.0921 | no |
| extra_trees | −4.4643 | 3.4854 | +3.6608 | 1.0452 | no |
| gradient_boosting | +0.0702 | 1.9638 | −4.0976 | 0.6034 | no |
| hist_gradient_boosting | +0.0044 | 0.1697 | −2.1785 | 1.1975 | no |

## Required status

| Model | Status | Approved |
|---|---|---|
| Original Random Forest | **ACTIVE** | **yes** |
| HistGradientBoosting | **EXPERIMENTAL** | **no** |

Verified live from `/api/v1/model-evaluation/models` and `/overview`: the active key is
`original_random_forest` with `approved: true`; HGB is `experimental` with `approved: false`.

## Metrics preserved (test split, 45,033 rows)

- Original RF: MAE ₹2,613.28, RMSE ₹4,739.32, R² 0.953121, MDAPE 11.7669%,
  P90 ₹7,186.82, bias +₹297.78.
- HGB: MAE ₹2,581.32, RMSE ₹4,566.78, R² 0.956472, but MDAPE 13.2325%, P90 ₹7,507.69,
  bias +₹368.45 — the reason better aggregates did not justify activation.

No candidate was retrained, activated or modified during Phase 22.
