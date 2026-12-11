# Phase 24 — Hyperparameter optimisation

## 1. Method

**Deterministic bounded grid.** Optuna is **NOT AVAILABLE** in this environment and was not installed, so
the study enumerates an explicit, reviewable candidate list instead of running a sampler.

Why this is defensible rather than a downgrade hidden as a choice:

* every candidate is written down in code (`registry.candidate_grid()`), so the search is auditable and
  reproducible;
* the per-family cap is enforced (`MAX_CANDIDATES_PER_FAMILY = 8`), so no run can grow unbounded;
* random search and Bayesian search both need a budget and a seed to be reproducible; a fixed grid needs
  neither and cannot accidentally favour a lucky sample.

The trade-off is real and recorded: a grid can only find improvements on the axes it enumerates, and it
cannot exploit interactions between axes it varies one at a time.

## 2. Budget actually used

| Stage | Rows | Candidates | Wall time |
| --- | --- | ---: | ---: |
| Screening | 60,000 train / 15,000 validation | 24 | 339.6 s (plus 26.3 s for the HistGradientBoosting re-run) |
| Finalists | 210,116 train / 45,004 validation | 8 | 482.5 s |
| Ensemble | 45,004 validation | 1 pairwise blend (11 weight points) | < 1 s |
| Freeze (refit + one test evaluation) | 210,116 / 45,033 | 1 | ~54 s fit |
| Cross-validation | 60,000, 3 GroupKFold folds | 2 models | a few minutes |

Threads: 8 (`PHASE24_JOBS`). Host: 12 logical CPUs.

## 3. Grid composition

| Family | Candidates | Axes varied |
| --- | ---: | --- |
| Random Forest | 8 | trees, depth, `max_features`, `min_samples_leaf`, `max_samples` |
| Extra Trees | 5 | depth, `max_features`, trees, split cost |
| HistGradientBoosting | 6 | learning rate/iterations, leaves, `min_samples_leaf`, L2, depth |
| Gradient Boosting | 5 | depth, learning rate/iterations, subsample, leaves |

Every Random Forest candidate except the baseline changes exactly one parameter, so a win or loss is
attributable. Boosting candidates vary two or three coordinated parameters (learning rate with iteration
count) because those are coupled by construction.

## 4. Selection rule

Ranking key: `(validation MAE, validation RMSE)` ascending. Implemented once, in
`analysis.rank_candidates`, and used by finalisation, ensemble member choice and freezing. It never
receives a test metric.

## 5. Incident: HistGradientBoosting failed on the first pass

First screening run: all six HistGradientBoosting candidates failed with

```
TypeError: Sparse data was passed for X, but dense data is required.
```

Cause: the Phase 3 preprocessor requests `sparse_output=True` for the one-hot block, producing a sparse
matrix; HistGradientBoosting requires dense input.

Fix: `runner.build_model()` requests a dense one-hot block **only** when the estimator is
`HistGradientBoostingRegressor`. The transformed features are unchanged (75 columns, same vocabulary), the
Phase 3 module is unchanged, and the other 18 candidates were reused from their completed records rather
than re-fit. The re-run completed all six in 21 s.

Because experiment ids are deterministic (`make_experiment_id`), the successful re-run wrote to the same
directory as the failed attempt, so the final evidence set contains one **completed** record per
HistGradientBoosting configuration and `screening.json` reports `failed: 0`. The failure history is
preserved only in this document and in the run transcript: the harness records a failure honestly when it
happens, but it does not keep a superseded failed record beside a completed run of the same configuration.
If the failure had persisted, the records would have stayed `failed` with no metrics — nothing would have
been fabricated.

## 6. What would change with Optuna

With Optuna available, the honest upgrade is TPE over the same bounded space with a fixed trial budget
(e.g. 40 trials per family), a fixed seed, and the same validation-only objective. That is a follow-up, not
a silent change: the current artifacts record `"method": "deterministic bounded grid (Optuna not
installed)"`, so any future study is distinguishable from this one.
