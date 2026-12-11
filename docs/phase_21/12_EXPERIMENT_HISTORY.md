# 12 — Experiment History

These are **recorded Phase 20 experiments from 2026-11-28**, not live training history. Opening the dashboard does not run a fit, search, prediction or model load.

## Recorded runs

| Model | Status | Training | Search budget | Artifact | 1,000-row latency | Result |
|---|---|---:|---:|---:|---:|---|
| Original Random Forest | Active | 102.50 s | — | 8,153,468 B | 49.47 ms | Selected/approved |
| Tuned Random Forest | Experimental | 345.81 s | 5 iter / 45,000 rows | 14,004,120 B | 66.89 ms | Ineligible |
| Extra Trees | Experimental | 197.66 s | 3 iter / 45,000 rows | 8,139,787 B | 45.86 ms | Ineligible |
| Gradient Boosting | Experimental | 101.93 s | 3 iter / 45,000 rows | 326,845 B | 18.61 ms | Ineligible |
| HistGradientBoosting | Experimental | 9.32 s | 8 iter / 60,000 rows | 887,302 B | 16.79 ms | Ineligible |

Search strategy for candidates: RandomizedSearchCV, scoring `neg_mean_absolute_error`. Common CV strategy: GroupKFold(3) by itinerary group. Seed: 42.

## Configuration highlights

### Original Random Forest

`n_estimators=100`, `max_depth=12`, `max_features=0.4`, `min_samples_leaf=2`, `bootstrap=true`, `criterion=squared_error`, `random_state=42`.

### Tuned Random Forest

`n_estimators=200`, `max_depth=12`, `max_features=0.7`, `min_samples_split=5`, `min_samples_leaf=8`, `bootstrap=false`.

### Extra Trees

`n_estimators=100`, `max_depth=12`, `max_features=0.7`, `min_samples_leaf=8`.

### Gradient Boosting

`n_estimators=200`, `max_depth=5`, `learning_rate=0.05`, `min_samples_leaf=2`, `subsample=1.0`.

### HistGradientBoosting

`max_iter=300`, `learning_rate=0.03`, `max_leaf_nodes=63`, `min_samples_leaf=50`, `l2_regularization=1.0`.

## UI representation

The section renders a table with model/status, a JSON configuration summary, CV strategy and seed, fit/search timing, artifact size, prediction latency, test MAE and a result sentence. The note above the table says “recorded Phase 20 experiments, not live training history”; every dashboard endpoint returns a `source: "phase_20"` marker and a note confirming no training occurs.

## Source evidence

- `artifacts/phase_20/metadata/<candidate>.json`
- `artifacts/phase_20/baseline/baseline.json`
- `artifacts/phase_20/model_comparison.csv`
- `artifacts/phase_20/evidence/performance.json`
- API snapshot: `artifacts/phase_21/evidence/experiments.json`
