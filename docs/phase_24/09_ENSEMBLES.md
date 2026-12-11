# Phase 24 — Ensembles

## 1. Design

One pairwise blend over the two best finalists, because a full combinatorial search would be unbounded and
hard to justify on a single validation split.

* Members: finalists ranked by validation MAE (`rank_candidates`).
* Weights: grid `w ∈ {0.0, 0.1, …, 1.0}` applied as `w·pred_A + (1−w)·pred_B`, scored on **validation MAE
  only**.
* The ensemble has no fitting step; members are already fitted on the full training partition.
* Persisted as a picklable `WeightedEnsemble` (`phase24/ensemble.py`) with member experiment ids, labels and
  weights in `manifest.json`.

## 2. Result

Members:

| Member | Val MAE |
| --- | ---: |
| Random Forest (`max_samples=0.7`) | 2,759.5547 |
| Random Forest (`leaf_8`) | 2,769.2725 |

Selected weights: **1.0 / 0.0**. Blend validation MAE: **2,759.5547** — identical to the stronger member.

## 3. Interpretation (honest version)

The weight grid selected the endpoint, i.e. **the ensemble collapsed to a single model**. Two Random Forests
that differ only in bootstrap sample size make highly correlated predictions, so any mix of them is worse
than the better one alone. The artifact is therefore a degenerate wrapper and must not be described as an
improvement.

Consequences:

* The frozen candidate is the *finalist*, not the ensemble (`stage_freeze` ranks finalists and ensembles
  together; the tie on validation MAE is broken by RMSE, which is also identical, and the finalist comes
  first in a stable sort).
* No ensemble test evaluation exists beyond the frozen finalist's single evaluation. The ensemble's test
  columns are `null` by design.
* A more useful ensemble study would need members from *different* families (e.g. Random Forest +
  HistGradientBoosting), or a proper stacking meta-learner trained on out-of-fold predictions. Neither was
  in scope, and with a weight step of 0.1 on a single validation split the result would still be fragile.

## 4. Evidence

* `artifacts/phase_24/ensemble.json` — members, weights, validation MAE.
* `models/phase24/experiments/p24_ensemble_pair_<hash>/` — `model.joblib` (14.3 MB: two members + weights),
  `manifest.json`, `metrics.json`, `record.json`.
* `artifacts/phase_24/frozen_choice.json` — `validation_ranking` shows the ensemble tied with the finalist.
