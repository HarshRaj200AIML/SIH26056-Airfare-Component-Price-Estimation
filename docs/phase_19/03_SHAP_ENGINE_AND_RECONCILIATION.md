# Phase 19 — SHAP Engine and Reconciliation

## Method

| Item | Value |
|---|---|
| Explainer | `shap.TreeExplainer(model, feature_perturbation="tree_path_dependent")` |
| Model | the served `RandomForestRegressor` from `models/phase3/best_model.joblib` |
| Input row | the exact transformed row produced by the pipeline's preprocessing step |
| Transformed columns | 75 |
| Source features | 20 |
| Aggregation | one-hot levels are summed back to their source input; every source feature is covered exactly once |
| SHAP version observed | 0.54.1 |
| Cache | existing `ExplanationService` cache, default 256 rows |

No surrogate model, no sampling approximation, no global importance substitution and no retrained
explainer are used. The endpoint reads the loaded model's own feature schema for the catalog.

## Contribution semantics

A contribution is the signed number of rupees that the source feature moved the model output away
from the baseline for **this row**:

- positive → the feature raised the estimate;
- negative → the feature lowered the estimate.

`positive_total_inr` and `negative_total_inr` cover **all** 20 source features. `contributions`
contains only the displayed top list (`top_k`), and `other_contributions_inr` is the signed sum of
the features outside that list. Therefore:

```
baseline_fare
  + sum(displayed contribution_inr)
  + other_contributions_inr
  = reconstructed_fare
```

and `reconstructed_fare` is compared with the served point estimate.

## Reconciliation statuses

| Status | Condition | UI behavior |
|---|---|---|
| `reconciled` | absolute difference ≤ 0.01 INR | “✓ matches the estimate” |
| `rounding_difference` | 0.01 < difference ≤ 0.05 INR | “✓ matches the estimate”, detail explains paise rounding |
| `outside_tolerance` | difference > 0.05 INR | warning: explanation unavailable for decisions |

Tolerance is `RECONCILIATION_TOLERANCE_INR = 0.05` and is returned with every response. A failure is
also logged server-side as `explanation_reconciliation_failed`; it is never silently rounded away.

## Observed verification (real model, 2026-11-28)

All four scenarios requested `top_k=20`, so `other_contributions_inr` is zero and the feature set must
equal the catalog.

| Scenario | Estimate | Baseline | Sum of 20 contributions | Reconstructed | Difference | Status |
|---|---:|---:|---:|---:|---:|---|
| Canonical Economy | ₹3,390.58 | ₹21,047.50 | −₹17,656.92 | ₹3,390.58 | ₹0.00 | reconciled |
| Business, 3 days left | ₹37,690.93 | ₹21,047.50 | +₹16,643.45 | ₹37,690.95 | ₹0.02 | rounding_difference |
| One stop, 1 day left | ₹14,168.99 | ₹21,047.50 | −₹6,878.51 | ₹14,168.99 | ₹0.00 | reconciled |
| Long window (49 days) | ₹3,206.04 | ₹21,047.50 | −₹17,841.45 | ₹3,206.05 | ₹0.01 | reconciled |

Checks performed per scenario: feature count 20, feature set equals `/explanations/features`,
unique features 20, `contributions_omitted=0`, `other=0`, additivity ≤ 0.05, `within_tolerance=true`,
exact disclaimer, deterministic-template marker and transformed count 75. **68/68 checks passed.**

## Top-k behavior

With the frontend's `top_k=12` on the canonical row:

- displayed contributions: 12
- omitted features: 8
- omitted remainder: −₹1.73
- reconstruction: ₹3,390.59 vs ₹3,390.58 → difference ₹0.01 → `reconciled`

The small omitted remainder is expected: most of the 20 features are already in the top 12.

## What SHAP does and does not mean here

- It explains **how this trained model produced this output for this row**.
- It does not explain an airline's pricing decision, cannot prove a cause, and does not predict what
  would happen if an input changed.
- Correlated inputs (airline, cabin, route, booking window) share attribution arbitrarily.
- The training corpus has no departure date or booking timestamp, so weekday, month, season, holiday
  and festival effects are not modelled.

The exact frontend disclaimer states this limitation verbatim; the response `caveat` repeats it in
endpoint-specific wording.
