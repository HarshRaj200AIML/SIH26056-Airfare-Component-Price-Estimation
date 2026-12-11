# Phase 20 — Phase 19 Compatibility

## Active engine unchanged

Phase 19's explanation engine still explains the **active Phase 3 model**, using
`shap.TreeExplainer` on `pipeline.named_steps["model"]` and aggregating the 75 transformed columns
back to the 20 source features. No Phase 19 file, route, schema or template was modified.

The canonical explanation endpoint returns the same estimate (₹3,390.58) and reconciliation result.
`backend/tests/test_phase19_explanations.py` passes **35/35**.

## Candidate SHAP compatibility

`artifacts/phase_20/evidence/shap_compatibility.json` (50 test rows, seed 42):

| Model | Algorithm | Supported | SHAP shape | Max additivity error | Aggregation error | Unmapped columns |
|---|---|---:|---|---:|---:|---|
| Original | RandomForest | Yes | 50×75 | ₹0.00 | ₹0.00 | none |
| RF tuned | RandomForest | Yes | 50×75 | ₹0.00 | ₹0.00 | none |
| ExtraTrees | ExtraTrees | Yes | 50×75 | ₹0.00 | ₹0.00 | none |
| GradientBoosting | GradientBoosting | Yes | 50×75 | ₹0.00 | ₹0.00 | none |
| HistGradientBoosting | HistGradientBoosting | Yes | 50×75 | ₹0.00 | ₹0.00 | none |

All five models:

- expose 75 transformed features and aggregate to exactly 20 source features;
- reconstruct `expected_value + sum(SHAP)` to the model prediction with zero measurable error;
- have no unmapped transformed columns.

## Caveats

- SHAP compatibility is tested on the test partition after selection, for compatibility only. It did
  not influence tuning or selection.
- Candidate explanations are **experimental** and are not exposed by the API. Only the active model's
  explanations are served.
- HGB is fed a dense matrix (it rejects sparse input) while the pipeline still emits the same values;
  TreeExplainer works on the dense matrix.
- TreeExplainer support is an implementation property, not evidence that a candidate is a better model.
- The candidate `expected_value` (₹21,051.78 for RF/ET/GB; ₹21,051.74 for HGB) differs from the
  original (₹21,047.50), as expected for different fitted models.

## Regression checks

- Phase 19 dedicated suite: **35 passed**.
- Phase 20 `test_phase19_explanation_regression`: canonical prediction, reconciliation and disclaimer
  all pass.
- Frontend ExplainPage tests: 7 passed within the 72-test suite.
- Playwright explanation journey: 2 passed within the 18-test suite.

No Phase 19 functionality was replaced, removed or bypassed.
