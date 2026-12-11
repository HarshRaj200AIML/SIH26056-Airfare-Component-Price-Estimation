# Phase 24 — Selection decision and handover

## 1. Decision

**Retain Phase 3 Random Forest as the active model. Promote nothing from Phase 24.**

Rationale:

1. The frozen candidate's gain is 0.49 % validation MAE and 0.32 % test MAE — smaller than the ±30 INR
   cross-validation spread.
2. On test it is better on MAE but **worse** on RMSE (+30.78 INR) and R² (−0.000611), i.e. the improvement is
   not consistent across error measures.
3. It worsens the documented weak segment (Hyderabad→Bangalore MAE 10,944.69 vs 10,503.19; bias +10,622.14
   vs +10,170.18) and increases Business bias.
4. It costs 7.7 MB and 0.038 ms/1000 rows — comparable to the incumbent — so there is no operational reason
   to take model risk for a statistically unproven gain.

The study's value is the evidence, not a new model: the Phase 3 configuration is confirmed to be at the
plateau for this feature set, and the remaining error is structural (premium cabins, one route, the
last-minute window).

## 2. What is available for a future phase

| Artifact | Path |
| --- | --- |
| Comparison table, 35 rows | `artifacts/phase_24/comparison.csv` |
| Segment CSVs (8 dimensions) | `artifacts/phase_24/segments/` |
| Bias/stability vs baseline | `artifacts/phase_24/bias_stability.csv` |
| Leaderboard + rank movement | `artifacts/phase_24/leaderboard.json` |
| Reproduction audit | `artifacts/phase_24/baseline_reproduction.json` |
| Cross-validation | `artifacts/phase_24/cross_validation.json` |
| Candidate models (11 persisted) | `models/phase24/experiments/<id>/` |
| Written report | `reports/phase24/phase24_report.md` |
| Logs | `artifacts/phase_24/logs/` |

Each persisted candidate directory contains `model.joblib`, `manifest.json`, `metrics.json`,
`record.json`, all labelled `experimental_not_active`.

## 3. Reproducing the study

```bash
PYTHONPATH=. ./.venv/Scripts/python.exe backend/scripts/phase24/run_phase24.py --stage all
```

Expected wall time on this host (12 CPUs, 8 threads): ~25 minutes. Requires the raw CSV at its documented
hash. `--force-prepare` rebuilds the cache; `--family` limits screening.

## 4. Recommended follow-ups (not started)

1. **Feature work beats model work here.** The residual is concentrated in premium cabins, one route and the
   last-minute window. A route×cabin interaction or a fare-tier feature is more promising than another
   0.3 % hyperparameter gain.
2. **Install LightGBM/XGBoost with approval**, then run the same harness with Optuna TPE (fixed seed, fixed
   trial budget) for a fair boosting comparison — Phase 3's historical LightGBM was within 0.05 % validation
   MAE, which is the most likely place a real gain hides.
3. **Ensemble across families** (Random Forest + HistGradientBoosting) rather than within one family.
4. **Repeated or nested validation** before any future promotion decision.

## 5. Final report checklist (§19)

1. Objective and scope — done (00, 04).
2. Baseline audit with hash and exact reproduction — done (01).
3. Dataset and split verification — done (03).
4. Feature contract preserved (20 features, 75 transformed) — done (03).
5. Experiment framework and isolation guards — done (02).
6. Bounded hyperparameter search method and budget — done (06).
7. Model families evaluated + availability matrix — done (05).
8. Screening results (24 candidates) — done (07).
9. Finalist results on full training data (8 candidates) — done (08).
10. Ensemble analysis, including the degenerate outcome — done (09).
11. Frozen candidate and the single test evaluation — done (10).
12. Global metrics with Phase 3 metric definitions — done (10).
13. Segment metrics across 8 dimensions — done (11).
14. Bias analysis and baseline comparison — done (11).
15. Cross-validation and stability, including rank movement — done (12).
16. Read-only research API (6 endpoints) — done (13).
17. Frontend page and navigation — done (14).
18. Test results (470 backend / 91 frontend, 14 skipped) — done (15).
19. Limitations, BLOCKED and NOT VERIFIED items — done (16).
20. Selection decision, artifact manifest and handover — this document.

## 6. Final verification outcome

`docs/phase_24/19_FINAL_VERIFICATION_AND_CLOSURE.md` records the independent re-check of this decision and
of the Phase 24 deliverables: Phase 3 hash and canonical prediction unchanged, 11 candidate artifacts intact
and all `experimental_not_active`, six live endpoints verified over HTTP, `/model-research` opened in a real
browser at 1440 px and 390 px, backend 470 passed / 14 skipped, frontend 91 passed, typecheck and build
clean. **Status: PASS with documented limitations.** Three corrections were needed and made (see 19 §15).

**Phase 25 has not been started.**
