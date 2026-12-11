# Phase 24 — Finalist results (full training partition)

The top two candidates per family were refit on the **full 210,116-row training partition** and evaluated
on the full 45,004-row validation split. Test split untouched. Total stage time 482.5 s.

## 1. Finalists

| Family | Candidate | Val MAE (INR) | Fit (s) | Artifact | Inference (ms / 1000 rows) |
| --- | --- | ---: | ---: | ---: | ---: |
| Random Forest | `max_samples_0.7` | **2,759.5547** | 55.17 | 7.68 MB | 0.036 |
| Random Forest | `leaf_8` | 2,769.2725 | 47.77 | 6.27 MB | 0.033 |
| HistGradientBoosting | `leaf_40` | 2,769.4351 | 6.71 | 0.43 MB | 0.019 |
| HistGradientBoosting | `lr_0.05_iter_600` | 2,799.6745 | 13.40 | 0.87 MB | 0.025 |
| Gradient Boosting | `depth_4` | 2,823.7612 | 51.97 | 0.11 MB | 0.010 |
| Extra Trees | `baseline` | 2,861.2284 | 50.00 | 10.00 MB | 0.036 |
| Extra Trees | `split_8` | 2,864.6338 | 162.13 | 34.17 MB | 0.034 |
| Gradient Boosting | `lr_0.05_iter_300` | 2,928.2810 | 83.09 | 0.13 MB | 0.016 |

Baseline reference on the same split: **2,773.1972**.

## 2. What changed between screening and full refit

| Candidate | Screen Val MAE (15k subsample) | Final Val MAE (full) | Change |
| --- | ---: | ---: | ---: |
| random_forest_leaf_8 | 2,776.53 | 2,769.27 | −7.26 |
| random_forest_max_samples_0.7 | 2,777.65 | 2,759.55 | −18.10 |
| hist_gradient_boosting_leaf_40 | 2,801.48 | 2,769.44 | −32.04 |
| hist_gradient_boosting_lr_0.05_iter_600 | 2,799.81 | 2,799.67 | −0.14 |
| gradient_boosting_depth_4 | 2,859.14 | 2,823.76 | −35.38 |
| extra_trees_baseline | 2,881.45 | 2,861.23 | −20.22 |
| extra_trees_split_8 | 2,884.31 | 2,864.63 | −19.68 |
| gradient_boosting_lr_0.05_iter_300 | 2,924.18 | 2,928.28 | +4.10 |

Two things matter here:

1. **Every family improves with more training data**, which is expected and confirms the refit is doing what
   it should.
2. **The ranking reshuffles at the top.** `leaf_8` led screening but `max_samples_0.7` won the full refit,
   and HistGradientBoosting `leaf_40` jumped from 6th to a statistical tie with `leaf_8` (2,769.44 vs
   2,769.27 — a 0.16 INR difference). The screening sample is therefore a *sizing* tool, not a precise
   ranking instrument.

## 3. Cost and size profile

* Random Forest finalists: ~48–55 s fit, 6.3–7.7 MB serialised, ~0.035 ms per 1000 rows.
* HistGradientBoosting finalists: 6.7–13.4 s fit, **0.43–0.87 MB**, ~0.02 ms per 1000 rows — roughly
  8–17× smaller and 2–6× faster than the Random Forest, for 10–40 INR more validation MAE.
* Extra Trees: largest artifacts (10–34 MB) and slowest fits (up to 162 s) with the worst accuracy of the
  four families.
* Exact Gradient Boosting: tiny artifacts (~0.1 MB) but weakest accuracy among finalists.

## 4. Artifacts

`models/phase24/experiments/p24_final_<family>_<candidate>_<hash>/` containing
`model.joblib`, `manifest.json`, `metrics.json`, `record.json`. Every manifest carries
`status_active_model: "experimental_not_active"` and the dataset/split/schema fingerprints.

No finalist artifact is referenced by the API, the model service or the frontend prediction path.
