# Phase 24 — Architecture

## 1. Isolation model

Phase 24 is a sibling of the production path, not a modification of it.

```
backend/app/ml/experiments/phase24/
    config.py        paths, guards, budgets, experiment identity
    fingerprints.py  dataset / schema / split hashes
    data.py          rebuild + verify the Phase 2 features and split (cache)
    registry.py      families, availability probes, bounded candidate grids
    runner.py        fit → evaluate → persist, under the active-model guard
    analysis.py      comparison table, ranking, blend weights, GroupKFold
    ensemble.py      picklable WeightedEnsemble
    study.py         stage orchestration and reporting
```

Read-only dependencies on the production code: `src.models.feature_spec`, `src.models.preprocessing`
(`build_pipeline`), `src.features.build_features`, `src.validation.leakage_checks`,
`src.data_processing.cleaning`, `src.evaluation.metrics` (`regression_metrics`). These are imported, never
copied — so metric and feature definitions cannot drift from Phase 3.

The package is **not imported by the prediction API**. The research API reads JSON/CSV evidence only; it
never loads a joblib artifact.

## 2. Write isolation

`assert_isolated_path()` accepts only:

* `models/phase24/` (candidate artifacts)
* `artifacts/phase_24/` (evidence, cache, logs, tables)
* `reports/phase24/` (written report)

Anything else — including `models/phase3/best_model.joblib` and `backend/app/**` — raises `Phase24Error`.

## 3. Stage pipeline

| Stage | Does | Test split? |
| --- | --- | --- |
| `prepare` | rebuild + verify dataset, split, schema; record library availability | no |
| `baseline` | re-fit the Phase 3 configuration; reproduction audit | one audit read of an already-published model |
| `screen` | bounded grid on a 60k/15k subsample | no |
| `finalize` | top 2 per family refit on the full training partition | no |
| `ensembles` | pairwise blend weights chosen on validation | no |
| `freeze` | choose ONE candidate on validation, then evaluate it once on test | **yes, once** |
| `cv` | GroupKFold(3) on a 60k training subsample | no |
| `report` | comparison, segments, bias/stability, leaderboard, markdown | no (aggregates recorded predictions) |

Stages are independently runnable and idempotent where it is safe: `screen` reuses a completed
deterministic experiment id instead of re-fitting, and `report` recomputes tables from records.

## 4. Experiment identity and provenance

`make_experiment_id(family, stage, hyperparameters, candidate_id)` hashes the configuration, so the same
configuration always receives the same id. Every record carries:

* dataset fingerprint (sha256 + bytes) and feature-schema fingerprint (features + category vocabulary)
* split counts and group-disjointness
* seed, library versions, thread count
* training row count, timings, artifact hash and size
* `status_active_model: "experimental_not_active"`

## 5. Failure handling

An experiment that raises is recorded with `status: "failed"`, its exception type and message, and **no
metrics**. Six HistGradientBoosting candidates failed this way on the first pass (sparse matrix into a
dense-only estimator); the fix was to request a dense one-hot block for that family only.

Because experiment ids are deterministic, the successful re-run wrote to the same directory, so the final
evidence set contains one completed record per configuration and `screening.json` reports `failed: 0`. The
incident is documented in `06_HYPERPARAMETER_OPTIMIZATION.md` rather than left as a stale failed record
next to a successful one with an identical id.
