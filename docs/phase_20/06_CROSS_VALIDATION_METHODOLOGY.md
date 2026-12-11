# Phase 20 — Cross-Validation Methodology

## Why GroupKFold

The corpus has no per-row date, so a chronological CV is impossible. Rows are also not independent:
the same itinerary (`flight|source|destination|class`) appears at many `days_left` values. A random
KFold would put the same itinerary in train and validation folds and overstate generalisation.

Phase 20 therefore uses **GroupKFold(3)** with `itinerary_group_id` as the group. This matches the
Phase 3 protocol and guarantees that no itinerary is split across folds.

This is **not** a temporal validation. No forward-in-time claim is made, because no date exists to
order.

## Design

| Item | Value |
|---|---|
| Splitter | `GroupKFold(n_splits=3)` |
| Group | `itinerary_group_id` |
| Tuning sample | 45,000 training rows (deterministic `random_state=42`) |
| HGB tuning sample | 60,000 training rows |
| Fold size | 15,000 rows for the 45k sample |
| Scoring | negative MAE for search; MAE/RMSE/R² for the CV report |
| Search | `RandomizedSearchCV`, `n_jobs=1`, `refit=False` |
| Final refit | full 210,116 training rows |
| Test rows in CV | 0 |

The sample is drawn only from `split == "train"`. The validation and test partitions are never passed
to `fit`, `RandomizedSearchCV` or `cross_validate`.

## Why a subsample for search

A full 210k × 3-fold search per configuration would cost tens of minutes per candidate on this machine.
The search sample keeps the protocol honest (grouped, deterministic, training-only) while bounding
runtime. The **winning configuration is refit on the full training partition**, so final validation/test
metrics are not subsample metrics.

This is a documented limitation of the search, not of the final model: the CV MAE is an estimate on a
45k/60k training subsample, while validation and test are full held-out partitions.

## Baseline CV result (same protocol)

| Metric | Value |
|---|---:|
| CV MAE mean | ₹2,729.947 |
| CV MAE std | ₹50.3496 |
| CV RMSE mean | ₹4,868.3636 |
| CV R² mean | 0.953926 |
| Train MAE mean (in-fold) | ₹1,970.6361 |
| Generalisation gap (CV − train) | ₹759.3109 |
| Fold MAEs | ₹2,768.4952 / ₹2,658.8255 / ₹2,762.5201 |
| CV wall time | 45.96 s |

The fold-to-fold spread (std ₹50.35) is small relative to the mean, so differences smaller than roughly
₹10–20 should not be treated as meaningful without additional evidence.

## Candidate CV results

Each candidate has:

- the search's best CV MAE (from `search_<model>.json`);
- a fresh `cross_validate` of the chosen configuration with MAE, RMSE, R², train scores and fold values
  (in `<model>.json`).

The CV check is run on the same sample, folds and seed as the baseline, so the comparison is paired.
Exact numbers are reported in [08_CANDIDATE_MODEL_RESULTS.md](08_CANDIDATE_MODEL_RESULTS.md).

## Reproducibility

- Search seed: 42.
- Sample seed: 42.
- Fold construction is deterministic for a fixed sample and group array.
- Model `random_state=42` for every stochastic estimator.
- `n_jobs` is a parallelism setting only; it does not change fitted predictions.
- All sampled configurations, their mean/std CV MAE and the winning parameters are persisted.

## What CV does not prove

- It does not test chronological generalisation.
- It does not cover unseen routes/airlines outside the six-metro corpus.
- It does not eliminate target noise from identical input vectors with different fares.
- It is not a production capacity or latency test.
