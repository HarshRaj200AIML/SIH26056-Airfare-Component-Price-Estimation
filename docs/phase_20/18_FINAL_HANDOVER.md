# Phase 20 — Final Handover

## Status and decision

**COMPLETE**, with one documented pre-existing backend failure.

**NO SUPERIOR CANDIDATE FOUND — ORIGINAL MODEL RETAINED.**

“Superior” means meeting the pre-registered validation/CV/overfitting guards. HistGradientBoosting
has a better independent-test MAE/RMSE/R², but it is worse on MDAPE, P90, bias, Economy, nonstop and
three low-cost carriers, and its validation gain is 0.004%. It was not used to overturn a selection
locked before test access. It is a candidate for a future pre-registered confirmation study, not an
activated replacement.

## 1. Dataset audit summary

- Raw: `data/raw/kaggle_flight_price_prediction_2022.csv`,
  SHA-256 `c27377aa4451d4427794523f3292dd2c2dc312f29c6d880aef4df1dcf1aaf7a3`.
- 300,153 rows, 12 columns, 0 missing cells, 0 exact duplicates, 0 removed.
- Target `price` (INR), range ₹1,105–₹123,071, mean ₹20,889.66, median ₹7,425.
- 20 model features (13 numeric, 7 categorical), 75 transformed columns.
- Split 210,116 train / 45,004 validation / 45,033 test, group-disjoint by itinerary; overlap 0.
- Dataset fingerprint `e0b9bf138950f6b22e5faf446f2327ff883378e6098225af6ffe5c64bcacd35b`.
- No per-row date or booking timestamp exists; no weekday/month/season features were invented.
- Full detail: [02_DATASET_AUDIT.md](02_DATASET_AUDIT.md), [03_DATA_QUALITY_AND_LEAKAGE.md](03_DATA_QUALITY_AND_LEAKAGE.md).

## 2. Original model metrics

| Metric | Validation | Test |
|---|---:|---:|
| MAE | ₹2,773.20 | ₹2,613.28 |
| RMSE | ₹5,270.37 | ₹4,739.32 |
| R² | 0.948543 | 0.953121 |
| MDAPE | 12.03% | 11.77% |
| P90 abs error | ₹7,634.73 | ₹7,186.82 |
| Bias | −₹442.73 | +₹297.78 |

## 3. Candidate algorithms evaluated

- Original RandomForestRegressor (protected baseline).
- RandomForest with tuned hyperparameters (`rf_tuned`).
- ExtraTreesRegressor.
- GradientBoostingRegressor.
- HistGradientBoostingRegressor.

XGBoost, LightGBM and CatBoost are not installed in the active venv; they were **not run** in Phase 20.
Phase 3's historical metrics for them remain metadata, not new experiments.

## 4. Hyperparameter search details

| Candidate | Iterations | Rows | Winning configuration | Search time |
|---|---:|---:|---|---:|
| RF tuned | 5 | 45,000 | 200 trees, depth 12, mf 0.7, leaf 8, split 5, bootstrap false | 1,021.2 s |
| ExtraTrees | 3 | 45,000 | 100 trees, depth 12, mf 0.7, leaf 8 | 154.1 s |
| GradientBoosting | 3 | 45,000 | 200 trees, lr 0.05, depth 5, subsample 1.0, leaf 2 | 110.3 s |
| HistGradientBoosting | 8 | 60,000 | 300 iters, lr 0.03, 63 leaves, leaf 50, L2 1.0 | 123.8 s |

`RandomizedSearchCV`, `GroupKFold(3)` by itinerary, seed 42, scoring negative MAE, `refit=False`.
ET/GB budgets were reduced from 5 to 3 after the RF search timing; the selection rule was unchanged.

## 5. Cross-validation results

| Model | CV MAE mean | CV std | CV train gap |
|---|---:|---:|---:|
| Original | **2,729.95** | 50.35 | 759.31 |
| RF tuned | 2,776.18 | 41.03 | 743.77 |
| ExtraTrees | 2,825.10 | **14.36** | 706.71 |
| GradientBoosting | 2,783.56 | 40.02 | 527.00 |
| HistGradientBoosting | 2,734.58 | 26.54 | 898.48 |

CV used 45,000 training rows (60,000 for HGB), 15,000/20,000 per fold, never validation or test.

## 6. Independent test results

| Model | MAE | RMSE | R² | MDAPE | P90 abs | Bias |
|---|---:|---:|---:|---:|---:|---:|
| Original | ₹2,613.28 | ₹4,739.32 | 0.953121 | **11.77%** | **₹7,186.82** | **+₹297.78** |
| RF tuned | ₹2,690.29 | ₹4,828.06 | 0.951349 | 12.22% | ₹7,739.83 | +₹286.67 |
| ExtraTrees | ₹2,681.27 | ₹4,832.05 | 0.951268 | 12.42% | ₹7,556.35 | +₹274.70 |
| GradientBoosting | ₹2,758.93 | ₹4,853.00 | 0.950845 | 13.67% | ₹7,523.41 | +₹409.36 |
| HistGradientBoosting | **₹2,581.32** | **₹4,566.78** | **0.956472** | 13.23% | ₹7,507.69 | +₹368.45 |

The same 45,033 test rows were used for every model. Test was not used for selection.

## 7. Route/cabin-wise results

| Segment | n | Baseline MAE | HGB MAE | HGB change |
|---|---:|---:|---:|---:|
| Economy | 31,607 | **₹1,203.68** | ₹1,260.13 | +4.69% |
| Business | 13,426 | ₹5,931.71 | **₹5,691.60** | −4.05% |
| Nonstop | 5,666 | **₹708.07** | ₹1,073.44 | +51.60% |
| Air India | 12,436 | ₹2,616.51 | **₹2,485.36** | −5.01% |
| Vistara | 17,286 | ₹3,861.21 | **₹3,793.61** | −1.75% |
| AirAsia | 2,920 | **₹1,074.41** | ₹1,204.86 | +12.14% |
| IndiGo | 7,696 | **₹1,205.33** | ₹1,299.64 | +7.82% |
| SpiceJet | 1,381 | **₹1,325.89** | ₹1,443.35 | +8.86% |

Across 58 segments with n ≥ 100, HGB is better on 28 and worse on 30. No segment has n < 485.
Hyderabad–Bangalore Business remains weak for every model: baseline MAE ₹15,057.34, HGB ₹12,981.65,
both with ~₹13k–₹15k positive bias. Full detail: [11_ROUTE_AND_CABIN_ANALYSIS.md](11_ROUTE_AND_CABIN_ANALYSIS.md).

## 8. Overfitting analysis

| Model | Train MAE | Validation MAE | Gap | Gap vs baseline |
|---|---:|---:|---:|---:|
| Original | ₹2,056.47 | ₹2,773.20 | ₹716.72 | 1.00× |
| RF tuned | ₹2,080.43 | ₹2,863.15 | ₹782.73 | 1.09× |
| ExtraTrees | ₹2,147.86 | ₹2,897.00 | ₹749.14 | 1.05× |
| GradientBoosting | ₹2,338.74 | ₹2,771.25 | ₹432.51 | 0.60× |
| HistGradientBoosting | ₹1,914.78 | ₹2,773.08 | ₹858.29 | 1.20× |

No catastrophic overfitting, but HGB has the lowest train error, largest gap and a test-only aggregate
advantage; the robust metrics do not improve. See [10_OVERFITTING_ANALYSIS.md](10_OVERFITTING_ANALYSIS.md).

## 9. Best candidate and selection rationale

- Best test MAE/RMSE/R²: **HistGradientBoosting**.
- Best validation MAE/RMSE: **GradientBoosting** (MAE edge 0.07%).
- Best CV: **Original**.
- Best robust error (MDAPE, P90, bias): **Original**.
- Best generalization gap: **GradientBoosting**.
- Most stable CV: **ExtraTrees**, at a worse mean.

The pre-registered rule required validation MAE improvement ≥0.25%, CV within 0.5%, validation RMSE
within 2%, and gap ≤2×. No candidate met all four. `selection.json` therefore locks
`selected: original_random_forest` before test access. HGB's test gain is documented but does not meet
the rule and is not consistent across cohorts.

## 10. Original model hash before and after

| Point | SHA-256 |
|---|---|
| Before | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` |
| After | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` |

Size unchanged at 8,153,468 bytes. Backup copy verified byte-identical at
`artifacts/phase_20/backups/models/best_model.joblib`.

## 11. Candidate model hashes

| Candidate | SHA-256 | Bytes |
|---|---|---:|
| `rf_tuned` | `0fb87bab51b5edaa234180df7802611eb5443c740e2255ede77c6061d43b212e` | 14,004,120 |
| `extra_trees` | `b6bfcd08155133f201b9bca7ce1426fe1c434348ac1b2a5116c7c6cc0af5826a` | 8,139,787 |
| `gradient_boosting` | `003f944976fa53a8fc331e3a36702dc5de92b48cb1694d7d40480da1163bb2a1` | 326,845 |
| `hist_gradient_boosting` | `43fed0b4e9429bc404a7937de279c223d023ec483974693f4ab9dbba1d6b10f2` | 887,302 |

## 12. Canonical prediction before and after

| Point | Estimate | Lower | Upper |
|---|---:|---:|---:|
| Before | **₹3,390.58** | ₹1,519.43 | ₹5,261.73 |
| After | **₹3,390.58** | ₹1,519.43 | ₹5,261.73 |

Candidate canonical estimates (experimental, not served): RF tuned ₹2,777.77; ExtraTrees ₹3,844.09;
GradientBoosting ₹4,800.83; HGB ₹5,106.70.

## 13. Phase 18 regression results

- `backend/tests/test_phase18_batch.py`: **37 passed**.
- Phase 20 adds a real upload → predict → results smoke test: passed.
- No Phase 18 source file changed; batch limits/template/search/export paths remain intact.

## 14. Phase 19 regression results

- `backend/tests/test_phase19_explanations.py`: **35 passed**.
- Canonical explanation: estimate ₹3,390.58, reconciliation within tolerance, disclaimer unchanged.
- All five models are TreeExplainer-compatible; 75→20 aggregation error ₹0.00.
- Phase 19 engine and active SHAP path untouched.

## 15. Backend/frontend/E2E test counts

| Suite | Count |
|---|---|
| Dedicated Phase 20 | **17 passed** |
| Full backend | **363 passed, 10 skipped, 1 failed** |
| Phase 18 focused | **37 passed** |
| Phase 19 focused | **35 passed** |
| Frontend Vitest | **72 passed** |
| TypeScript | **passed** |
| Production build | **passed** |
| Playwright E2E | **18 passed** |

The one failure is the pre-existing `test_model_info_has_no_paths_or_secrets`, caused by missing
`reports/phase3/bias_by_cabin.csv` and `error_by_route.csv`. It was not hidden or weakened.

## 16. Security audit

- Bandit `backend/app`: **0 findings**.
- npm audit production: **0 vulnerabilities**.
- pip-audit: **8 pre-existing advisory entries in pyarrow 21.0.0, pytest 8.4.2 and black 25.12.0**;
  none is on the FastAPI runtime path; no dependency upgraded.
- Secret/path scan test: passed.
- No new endpoint, auth flow, database table or external service.
- PostgreSQL/Redis/Docker/Caddy unavailable; their tests are skipped, not claimed.

## 17. Performance benchmark

| Model | Fit | Artifact | Load | Warm 1-row | Warm 1,000 rows |
|---|---:|---:|---:|---:|---:|
| Original | 102.5 s | 8.15 MB | 1.55 s | 44.03 ms | 49.47 ms |
| RF tuned | 345.8 s | 14.00 MB | 279 ms | 56.85 ms | 66.89 ms |
| ExtraTrees | 197.7 s | 8.14 MB | 138 ms | 44.52 ms | 45.86 ms |
| GradientBoosting | 101.9 s | 0.33 MB | 24 ms | **7.32 ms** | 18.61 ms |
| HistGradientBoosting | **9.3 s** | 0.89 MB | 43 ms | 10.89 ms | **16.79 ms** |

Total search/refit time for candidates was about 39.5 minutes. Timings are local wall clock, not a
production SLA; no load or concurrency test was run.

## 18. Files created and modified

Created:

- `backend/tests/test_phase20_optimization.py` (17 tests) and backup.
- `artifacts/phase_20/scripts/00_baseline_audit.py` … `07_benchmark.py` (8 scripts).
- `docs/phase_20/00_EXECUTIVE_SUMMARY.md` … `18_FINAL_HANDOVER.md` (19 reports).
- `artifacts/phase_20/` data, models, metadata, evidence, logs and backups (see `EVIDENCE_INDEX.md`).
- Candidate models and metadata; comparison/segment CSVs; selection/test/residual/overfitting JSON.

Modified:

- **No pre-existing project source, test, model, config or documentation file was modified.**
- The active model file is byte-identical.
- `.venv` gained the audit-only `bandit` and `pip-audit` tools; project requirements/lockfiles were not
  changed.

## 19. Backup locations

- `artifacts/phase_20/backups/models/best_model.joblib` — original model copy (hash verified).
- `artifacts/phase_20/backups/metadata/` — original model metadata, metrics, feature schema.
- `artifacts/phase_20/backups/scripts/` — all eight Phase 20 scripts.
- `artifacts/phase_20/backups/tests/test_phase20_optimization.py` — test backup.

## 20. Remaining limitations

1. XGBoost, LightGBM and CatBoost are not installed; they were not re-run. Their Phase 3 numbers are
   historical metadata, not Phase 20 evidence.
2. No date, booking timestamp or exact clock time exists; no temporal/seasonal effects are modelled.
3. No parquet engine; the reconstructed dataset is a 95 MB pickle, not the Phase 3 parquet path.
4. Hyperparameter search is sampled and budget-bounded; ET/GB got three samples, RF five.
5. Single train/validation/test split; no repeated nested CV or bootstrap confidence intervals.
6. HGB's test-only advantage is mixed and not activated; a new pre-registered study is required before
   any replacement.
7. The known `test_model_info_has_no_paths_or_secrets` failure remains because two Phase 3 report CSVs
   are absent. The current `known_weaknesses` API list is empty as a result.
8. 10 tests are skipped because PostgreSQL, Redis, Docker and Caddy are unavailable; they are not
   claimed as passing.
9. No production load, concurrency, memory-profiling or penetration test was run.
10. Candidate SHAP compatibility is experimental; the served explanation engine remains Phase 19 on
    the original model.
11. No deployment, cloud infrastructure, domain, TLS, paid service or Git command was used.
12. No Phase 21/22 work or presentation was produced.
