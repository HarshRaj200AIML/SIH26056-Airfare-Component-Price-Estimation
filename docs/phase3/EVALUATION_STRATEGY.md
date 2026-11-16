# Phase 3 — Evaluation Strategy

**Project:** SIH 2026 / SIH26056 — Airfare Component, Price Estimation
**Scope:** how every Phase 3 model is trained, validated, tuned and compared, and what the numbers do
and do not mean.

Every figure in this document was produced by the code in `src/` and is reproducible with the commands
in `PHASE3_FINAL_REPORT.md`. Nothing here is estimated or illustrative.

---

## 1. Data and splits

Phase 2 produced a single audited feature table and a persisted three-way split. Phase 3 **reuses that
split verbatim** — it does not re-split, re-shuffle or re-derive it.

| Partition | Rows | Share |
|---|---:|---:|
| train | 210,116 | 70.0% |
| validation | 45,004 | 15.0% |
| test | 45,033 | 15.0% |
| **total** | **300,153** | 100% |

* Source: `data/features/feature_dataset.parquet`, column `split`.
* Row-identity manifests: `data/splits/{train,validation,test}_manifest.json` (row-id hashes), so the
  exact membership can be verified after any rerun.
* Seed: `42`, used for splitting (Phase 2), tuning, model construction and figure sampling.

## 2. What the grouping is, and what it measures

The split is **group-disjoint on `itinerary_group_id`**, not chronological.

`itinerary_group_id` is a Phase 2 identifier for one *itinerary*: the same flight (airline + flight
code + route + departure/arrival slots) observed at several booking windows (`days_left`). Splitting
on it means every observation of a given itinerary lands entirely in one partition.

**Why this matters.** Without grouping, the same itinerary would appear in train and test at different
`days_left`. A model could then memorise "this flight costs about ₹X" and appear accurate while having
learned nothing transferable. Group-disjoint evaluation forces the model to generalise to **unseen
itineraries**.

**What it measures:** generalisation to itineraries not present during training, drawn from the same
corpus, airlines, routes and booking windows.

**What it does not measure:**

* **No forward-in-time generalisation.** The corpus has no departure date and no booking timestamp.
  `days_left` is a relative booking window, not a calendar date. Nothing here supports a claim about
  future fares, seasons, holidays or a different collection year.
* **No new-airline / new-route extrapolation.** All six airlines and all 30 directional routes appear
  in training, so unknown carriers are rejected at inference rather than silently encoded as zeros.

Phase 2's leakage audit reported one unresolved WARN (`temporal_ordering`), carried forward unchanged;
see `docs/phase3/PHASE3_FINAL_REPORT.md` §13.

## 3. Protocol: who sees the test set

| Stage | Data used |
|---|---|
| Hyperparameter search | training partition only, on a deterministic subsample |
| Cross-validation | training partition only, 3 group folds |
| Final refit | **full** training partition (210,116 rows) |
| Model comparison | validation metrics |
| Final reporting | test metrics, computed once per candidate |

The test split is never used to choose a hyperparameter, a preprocessing choice or a model. Selection
ranks candidates by **validation MAE** (tie-break: validation RMSE). Where the validation winner and
the test winner differ, that disagreement is *reported* as a stability signal — it is not resolved by
switching to whichever model looks better on test.

## 4. Cross-validation and hyperparameter search

* `GroupKFold(n_splits=3)` over `itinerary_group_id`, applied to the training partition, so folds are
  itinerary-disjoint and CV scores are comparable to the final evaluation.
* `RandomizedSearchCV`, `scoring="neg_mean_absolute_error"`, `refit=False`; the winning configuration
  is then refit by hand on the **full** training partition.
* Splits are materialised as an explicit list. (A one-shot generator would be consumed by the first
  candidate — a real bug caught and fixed during development.)
* Search runs on a deterministic subsample of the training partition, not on all 210,116 rows.

**Search budget.** This environment reports **2 CPU cores**. A wide sweep would cost tens of minutes
per model for a marginal gain, so budgets are deliberately small and are stated with every result:

| Model | `n_iter` | Search rows | Best params found | CV MAE |
|---|---:|---:|---|---:|
| Ridge | 4 (grid) | 60,000 | `alpha=100.0` | 4,739.43 |
| Lasso | 4 (grid) | 60,000 | `alpha=100.0` | 4,628.53 |
| Random Forest | 2 | 25,000 | `n_estimators=100, max_depth=12, max_features=0.4, min_samples_leaf=2` | 2,806.35 |
| Extra Trees | 2 | 25,000 | `n_estimators=150, max_depth=12, max_features=0.4, min_samples_leaf=2` | 2,929.47 |
| Gradient Boosting | 2 | 25,000 | `n_estimators=80, max_depth=3, learning_rate=0.05, subsample=0.6` | 3,231.91 |
| XGBoost | 3 | 40,000 | `n_estimators=300, max_depth=6, learning_rate=0.1, subsample=0.7, colsample_bytree=0.9, reg_lambda=1.0` | 2,847.85 |
| LightGBM | 3 | 40,000 | `n_estimators=300, num_leaves=63, learning_rate=0.05, feature_fraction=0.9, bagging_fraction=0.9, min_child_samples=20` | 2,762.47 |
| CatBoost | 2 | 30,000 | `iterations=400, depth=6, learning_rate=0.1, l2_leaf_reg=3` | 2,820.85 |

Full search results (every sampled configuration and its fold scores) are in
`data/phase3/tuning/<model>.json`. CV MAE on a subsample is an *optimistic, low-variance* estimate for
ranking configurations only; the reported quality figures come from validation and test.

Ridge and Lasso both selected `alpha=100.0`, the edge of the searched grid. The grid was not extended,
because a larger penalty moves these models further from the ensembles that dominate them and the
search budget is better spent there. This boundary result is recorded rather than hidden.

## 5. Metrics and why they are the right ones

Defined once in `src/evaluation/metrics.py` and used identically for every model.

| Metric | Meaning here |
|---|---|
| **MAE** (₹) | Primary metric. Average absolute error in rupees; interpretable and robust to the fare tail. |
| **RMSE** (₹) | Penalises large misses; drives the risk picture (fares reach ₹123,071). |
| **R²** | Share of fare variance explained, on the same split. |
| **MdAPE** (%) | Median absolute percentage error — the typical relative miss. |
| **MAPE** (%) | Reported but not used for ranking: percentages are dominated by cheap fares, and the metric is undefined at zero. The corpus minimum is ₹1,105, so it is computable — but it rewards accuracy on ₹1,200 tickets far more than on ₹60,000 ones. MdAPE and p90 error are the honest companions. |
| **p90 absolute error** | The tail a user actually experiences. |
| **Bias** (`mean(pred − actual)`) | Detects systematic over/under-prediction, which MAE hides. |
| **Fit / predict time** | Wall clock: full-training refit, and prediction throughput per 1,000 rows. |

## 6. Leakage controls

1. **Pipeline-only fitting.** Imputation, scaling and one-hot encoding live inside a `Pipeline`, so
   they are fitted on the training fold of *every* CV fit and once more on the full training partition.
   There is no global preprocessor fitted before splitting.
2. **Explicit feature contract.** `MODEL_FEATURES` is a fixed list of 20 columns. `audit_features()`
   raises if any identifier, audit, flag or target-derived column is included.
3. **Excluded by design:** `flight` (1,561-cardinality identifier and the split group key), `route`,
   `route_unordered`, `duration_hours` (duplicate of `duration_minutes`), `booking_window_category` /
   `lead_time_group` (binned copies of `days_left`), `is_same_city` (constant), all `audit_*` /
   `flag_*` columns, and every outlier flag computed from the target.
4. **Test isolation.** Selection uses validation MAE only (§3).
5. **Artifact the split itself.** Row-id manifests let any reviewer confirm that test rows were never
   in training.

## 7. Reproducibility

* Fixed seed `42` everywhere; seeded `RandomState` for sampling and search.
* Deterministic subsample: `DataFrame.sample(n, random_state=42)`.
* Search splits materialised, not generated lazily (§4).
* Serialised pipeline (`models/phase3/best_model.joblib`) re-loads in a fresh process and reproduces
  identical predictions — asserted by `tests/phase3/test_phase3.py::test_model_loads_in_a_fresh_process`.
* Every reported number is read from the JSON/CSV artefacts written by the runs, never transcribed by
  hand into code.

## 8. Known limitations of this evaluation

1. **No temporal validation.** No departure date exists, so a chronological split cannot be built. If a
   dated corpus is acquired later, chronological validation must be run separately and reported
   separately — it is not interchangeable with this result.
2. **Single corpus, single market.** Six Indian metros, one collection window. Coverage figures and
   error bands do not transfer to other markets or years without revalidation.
3. **Group-disjoint ≠ independent.** Itineraries within one route still share route-level structure;
   the test partition is harder than a random row split but not a fully independent sample.
4. **Subsample tuning.** Search ran on 25k–50k training rows (§4). Best configurations on the full
   210,116 rows could differ; the refit is on full data, the *choice* is not.
5. **Irreducible noise floor.** 305 itineraries in the corpus show different fares under identical
   published conditions. No feature set can resolve those; part of the reported MAE is this floor.
6. **Hyperparameter budgets, not convergence.** Two sampled configurations do not prove a model
   family's best achievable performance.
