# Phase 20 — Artifact Integrity

## Hashes and sizes

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `models/phase3/best_model.joblib` (original) | 8,153,468 | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` |
| `artifacts/phase_20/models/rf_tuned.joblib` | 14,004,120 | `0fb87bab51b5edaa234180df7802611eb5443c740e2255ede77c6061d43b212e` |
| `artifacts/phase_20/models/extra_trees.joblib` | 8,139,787 | `b6bfcd08155133f201b9bca7ce1426fe1c434348ac1b2a5116c7c6cc0af5826a` |
| `artifacts/phase_20/models/gradient_boosting.joblib` | 326,845 | `003f944976fa53a8fc331e3a36702dc5de92b48cb1694d7d40480da1163bb2a1` |
| `artifacts/phase_20/models/hist_gradient_boosting.joblib` | 887,302 | `43fed0b4e9429bc404a7937de279c223d023ec483974693f4ab9dbba1d6b10f2` |
| `artifacts/phase_20/data/feature_dataset.pkl` | 95,032,741 | `f8fd20b15884b6fbc42684c037a229d6fe5c5e78552228c3b48a26600abb0805` |
| `artifacts/phase_20/metadata/selection.json` | 2,597 | `2050db0af6e2cb7d949536aee7b46556dca50c6aa2fe3e34f2253f5c5694fab2` |
| `artifacts/phase_20/metadata/test_results.json` | 6,275 | `c637e3d7c756f737cb1c38696a89518812596296710193b65a9a4b08a0c1033c` |
| `artifacts/phase_20/metadata/residuals.json` | 12,153 | `3fdcb9be11a4a105b40c7479039ed957d2deced921ca23e347af36ef1cfaa197` |
| `artifacts/phase_20/metadata/overfitting.json` | 1,773 | `fdb13a843deafd261d9cd7f175a886e58bc788a65b0b1870e430e60dad30a34e` |

Dataset content fingerprint:
`e0b9bf138950f6b22e5faf446f2327ff883378e6098225af6ffe5c64bcacd35b`.

The original hash is unchanged before and after every experiment. The final check
(`evidence/final_integrity.json`) passed all 11 checks:

- original hash and size;
- feature order and pipeline steps;
- canonical estimate and both interval bounds;
- dataset fingerprint presence;
- selection locked before test;
- candidate hashes match metadata;
- selected model is a valid key.

## Isolation

- Candidates live only in `artifacts/phase_20/models/`.
- The API's `ModelService` reads `models/phase3/best_model.joblib`; no candidate path is referenced by
  the application.
- `models/phase3` was not written to during Phase 20.
- No candidate metadata is copied into `models/phase3`.
- `test_candidate_artifacts_are_isolated_and_hashed` asserts the expected structure.

## Metadata completeness

Each candidate JSON contains: algorithm, best/full parameters, target transform, training row counts,
`test_rows_used: 0`, feature order (20), transformed count (75), preprocessing description, CV
configuration, search configuration, train/validation metrics, timings, dataset fingerprint, artifact
path/size/hash.

## Backups

`artifacts/phase_20/backups/` contains:

- `models/best_model.joblib` — byte-identical copy of the original
  (hash verified as `da384bc6…96bf6f4`);
- `metadata/model_metadata.json`, `model_metrics.json`, `feature_schema.json`;
- `scripts/` — copies of the eight Phase 20 scripts;
- `tests/test_phase20_optimization.py`.

No pre-existing project source file was modified, so no source backup was required. Files created by
Phase 20 were backed up after their final edit.

## What is not hashed

- Logs are append-only evidence and are not part of the model contract.
- `dataset_audit.json` and other evidence JSONs have their own hashes in
  `evidence/model_hashes.json`.
- The raw CSV is protected by the hash recorded in the audit and manifest.

## Reproduction

```
export PYTHONPATH="." PYTHONIOENCODING=utf-8
./.venv/Scripts/python.exe artifacts/phase_20/scripts/00_baseline_audit.py
./.venv/Scripts/python.exe artifacts/phase_20/scripts/01_build_dataset.py
./.venv/Scripts/python.exe artifacts/phase_20/scripts/02_verify_baseline_split.py
./.venv/Scripts/python.exe artifacts/phase_20/scripts/03_train_candidates.py
./.venv/Scripts/python.exe artifacts/phase_20/scripts/04_select_and_test.py
./.venv/Scripts/python.exe artifacts/phase_20/scripts/05_shap_compatibility.py
./.venv/Scripts/python.exe artifacts/phase_20/scripts/06_final_integrity.py
./.venv/Scripts/python.exe artifacts/phase_20/scripts/07_benchmark.py
```
