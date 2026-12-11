# Phase 24 — Limitations, blocked items and not-verified items

Nothing here is presented as a success. Where a thing could not be done, it is marked.

## 1. BLOCKED / NOT AVAILABLE

| Item | Status | Detail |
| --- | --- | --- |
| XGBoost | **NOT AVAILABLE** | not installed; installation requires approval and was not attempted. No metrics exist for it in Phase 24. |
| LightGBM | **NOT AVAILABLE** | same. Phase 3's historical LightGBM numbers exist in `models/phase3/model_metrics.json` and are **not** reused as Phase 24 measurements. |
| CatBoost | **NOT AVAILABLE** | same. |
| Optuna | **NOT AVAILABLE** | hyperparameter optimisation therefore uses a deterministic bounded grid. Method string recorded in every artifact. |
| Parquet export/read | **NOT AVAILABLE** | `pyarrow` absent. Worked around by rebuilding features in memory via the Phase 2 functions and caching with joblib. Not a failure — but it means a parquet-based rerun is not exercised here. |
| Peak memory measurement | **NOT VERIFIED** | `psutil` absent. Records state `"peak process RSS not instrumented"`. |
| PostgreSQL-backed research storage | **NOT VERIFIED** | no PostgreSQL server (`TEST_POSTGRES_URL` unset); 14 integration tests skipped. Phase 24 does not use a database at all. |

## 2. Methodological limitations

* **One validation split.** Selection, ensemble weights and freezing all use the same 45,004-row validation
  set. Repeated holdout or nested CV was out of budget; the CV stage mitigates but does not remove this.
* **Screening is a sizing tool, not a ranking instrument.** 60k/15k screening produced rank changes of up to
  six places after the full refit (HistGradientBoosting `leaf_40`: 6th → 3rd).
* **Statistical significance is not established.** The 13.64 INR validation MAE gain is smaller than the
  ±30–35 INR fold spread; the test result is mixed (MAE better, RMSE/R² worse).
* **The ensemble is degenerate.** Weight grid chose 1.0/0.0; no ensemble benefit was demonstrated.
* **Feature set frozen.** No feature engineering, no target transform, no additional data. Any accuracy
  ceiling caused by the features is untouched.
* **Metric caveats.** MAPE is unstable for cheap fares and is never called accuracy; R² is variance
  explained. MdAPE and P90 error are always reported beside them.
* **No temporal signal.** The corpus has no departure date; no weekday/season/holiday effect is modelled and
  no chronological accuracy is claimed. `make_splits` records this explicitly.

## 3. Result limitations

* Test RMSE is 30.78 INR **worse** and test R² 0.000611 **lower** than the baseline; only MAE improves.
* The documented Hyderabad→Bangalore weakness is **not fixed** — the frozen candidate is 440 INR worse on
  MAE and 452 INR worse on bias for that segment.
* Business-cabin bias increases by 111.42 INR under the frozen candidate.
* Last-minute bookings (0–3 days) are under-predicted by ~1,542 INR; long windows over-predicted by ~633 INR.
* Cheap fares are systematically over-estimated by ~706 INR.

## 4. Verification limitations

* `/model-research` was not viewed in a browser in this phase; covered by 4 component tests plus typecheck
  and build. Layout and visual polish are **NOT VERIFIED**.
* No deployment, no staging, no load test. Phase 24 adds no runtime dependency to the prediction service, so
  its operational risk is limited to one extra read-only router and one extra lazy-loaded page.
* The six HistGradientBoosting first-pass failures were overwritten by successful re-runs at the same
  deterministic experiment id; the failure is documented but the failed records no longer exist on disk.

## 5. Out of scope (by instruction)

* Promoting, renaming or replacing the Phase 3 model.
* Git operations, deployments, cloud hosting, domains, certificates, paid infrastructure.
* Installing PostgreSQL, Redis, Docker or any ML dependency without approval.
* Starting Phase 25.
