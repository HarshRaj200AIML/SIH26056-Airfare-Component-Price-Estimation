# Phase 24 — Executive summary

**Scope:** advanced ML algorithms, bounded hyperparameter optimisation and model research for the
SIH26056 airfare regression task. **Research only.** The Phase 3 Random Forest remains the active model
and no candidate was promoted, renamed or deployed.

## What was built

| Component | Location |
| --- | --- |
| Experiment package (config, data, registry, runner, analysis, ensemble, study) | `backend/app/ml/experiments/phase24/` |
| CLI (staged, resumable, bounded) | `backend/scripts/phase24/run_phase24.py` |
| Read-only research API (6 endpoints) | `backend/app/api/routes/model_research.py`, `backend/app/services/model_research_service.py`, `backend/app/schemas/model_research.py` |
| Frontend page `/model-research` | `frontend/src/pages/ModelResearchPage.tsx` |
| Candidate artifacts | `models/phase24/experiments/<experiment_id>/` |
| Evidence, tables, logs | `artifacts/phase_24/` |
| Written report | `reports/phase24/phase24_report.md` |

## Headline results

Baseline reproduction is **exact**: the Phase 3 configuration re-fit under this harness produces test
MAE 2613.2787, RMSE 4739.3159, R² 0.953121 — deltas 0.0 against the published Phase 3 numbers.

24 bounded candidates were screened (8 RF, 5 Extra Trees, 6 HistGradientBoosting, 5 Gradient Boosting) on
60,000 training / 15,000 validation rows; 8 finalists were refit on the full 210,116-row training
partition. Selection used validation MAE only.

The frozen candidate is **Random Forest (`max_samples=0.7`)**:

| split | MAE | RMSE | R² | MAPE | MdAPE | P90 | bias |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| validation | 2,759.55 | 5,266.67 | 0.948616 | 17.07 % | 11.79 % | 7,466.29 | −442.90 |
| test (single evaluation) | 2,604.84 | 4,770.10 | 0.952510 | 17.69 % | 11.84 % | 7,158.02 | +333.68 |

Against the baseline: **−13.64 INR validation MAE (−0.49 %)** and **−8.44 INR test MAE (−0.32 %)**.
That is a real but small improvement, and it is **not** a clean win: test RMSE is 30.78 INR *worse* and
test R² is 0.000611 *lower* than the baseline. All of this is reported, not smoothed over.

## Honest negatives

* `xgboost`, `lightgbm`, `catboost` and `optuna` are **NOT AVAILABLE** in this environment (they were not
  installed without approval). No placeholder metrics exist for them.
* The validation-selected ensemble collapsed to a single member (weights 1.0 / 0.0) and therefore adds
  nothing; it is recorded as such.
* The documented weak segment is **not fixed**: Hyderabad→Bangalore (all cabins, test, n=1,450) has MAE
  10,944.69 and bias +10,622.14 for the frozen candidate, against the reproduced Phase 3 10,503.19 /
  +10,170.18. Business-cabin fares remain systematically over-predicted.
* Improvement is within the noise seen across folds; GroupKFold means differ by ~2.5 INR between the two
  best Random Forests while their fold spread is ~30–35 INR. This is a stability signal, not a promotion
  case.

**Status of every Phase 24 artifact: `experimental_not_active`. Promotion: NONE.**
