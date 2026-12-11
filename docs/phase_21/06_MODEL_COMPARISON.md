# 06 — Model Comparison

The dashboard renders five separate metric charts and one sortable table. It does not compute an undocumented combined score.

## Test metrics

| Model | Test MAE | Test RMSE | Test R² | Status |
|---|---:|---:|---:|---|
| Original Random Forest | **₹2,613.28** | **₹4,739.32** | **0.953121** | Active / approved |
| HistGradientBoosting | ₹2,581.32 | ₹4,566.78 | 0.956472 | Experimental |
| Extra Trees | ₹2,681.27 | ₹4,832.05 | 0.951268 | Experimental |
| Tuned Random Forest | ₹2,690.29 | ₹4,828.06 | 0.951349 | Experimental |
| Gradient Boosting | ₹2,758.93 | ₹4,853.00 | 0.950845 | Experimental |

## Cross-validation and validation

| Model | CV MAE | CV std | Validation MAE | Validation RMSE |
|---|---:|---:|---:|---:|
| Original Random Forest | ₹2,729.95 | 50.3496 | ₹2,773.20 | ₹5,270.37 |
| HistGradientBoosting | ₹2,734.58 | 26.5405 | ₹2,773.08 | ₹5,155.56 |
| Extra Trees | ₹2,825.10 | 14.3550 | ₹2,897.00 | ₹5,463.31 |
| Tuned Random Forest | ₹2,776.18 | 41.0346 | ₹2,863.15 | ₹5,392.06 |
| Gradient Boosting | ₹2,783.56 | 40.0211 | ₹2,771.25 | ₹5,054.42 |

## How the charts read

- **Test MAE** and **Test RMSE**: lower is better. RMSE is more sensitive to large errors.
- **Test R²**: higher is better, but it measures explained variance, not accuracy. A model can have a high R² and still make large rupee errors.
- **CV MAE**: lower is better. The grouped CV was run before the held-out test evaluation.
- **Validation MAE**: lower is better. This is the metric used by the pre-registered selection rule.

The active model is blue in each chart; experimental candidates are grey. Every chart also has a table row and a screen-reader label, so colour is not the only carrier of meaning.

## Status derivation

`selection.json:selected` is `original_random_forest`. The service marks only that key `approved: true` and `status: "active"`. All four other keys are `experimental` and `approved: false`, including HistGradientBoosting despite its best test MAE/RMSE/R².

## Source evidence

- `artifacts/phase_20/model_comparison.csv`
- `artifacts/phase_20/metadata/selection.json`
- `artifacts/phase_20/metadata/cv_baseline.json`
- Candidate metadata JSON files

The API snapshots are in `artifacts/phase_21/evidence/models.json` and `comparison.json`. Backend tests assert exact values against the CSV.
