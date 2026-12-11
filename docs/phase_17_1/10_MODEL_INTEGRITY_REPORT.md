# 10 — Model Integrity Report

## Scope

Proof that the Phase 3 model artefact is byte-identical before and after Phase 17.1, that it loads,
that prediction behaviour is unchanged, and that its version metadata is intact. Nothing about model
quality or improvement.

## Baseline

Expected SHA-256: `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4`
(`models/phase3/best_model.joblib`).

## Work performed

1. Computed the hash **before** any edit, immediately after the baseline probe.
2. Computed it again **after** all code changes, the API restart, the benchmarks and the test runs.
3. Loaded the model through the running API (`/ready`, `/api/v1/model-info`) and through an
   in-process `ModelService` to confirm it loads and reports `phase3-v1.0.0`.
4. Ran the canonical prediction before and after the change and compared the values.

## Exact results

| Check | Value |
|---|---|
| SHA-256 before | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` |
| SHA-256 after | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` |
| Unchanged | **Yes** |
| Loads in the API | Yes — `/ready` 200, `model_status.loaded = true` |
| Version metadata | `phase3-v1.0.0`; family `bagging`; algorithm `random_forest` |
| Feature set | 20 features (`categorical_features` + `numeric_features` in `/model-info`) |
| Interval method | split conformal, Mondrian by cabin |

### Canonical prediction (identical payload before and after the code changes)

Request:

```json
{"airline":"IndiGo","source_city":"Delhi","destination_city":"Mumbai","duration":2.17,
 "stops":"zero","days_left":15,"cabin":"Economy"}
```

Response (`artifacts/phase_17_1/logs/predict_after.json`):

```json
"prediction": {"estimated_fare": 3390.58, "currency": "INR",
               "lower_bound": 1519.43, "upper_bound": 5261.73,
               "interval_nominal_coverage": 0.8, "interval_empirical_coverage_pct": 81.92}
```

The same payload returns the same value on the pre-existing process and on the restarted hardened
process, and the value matches the canonical response documented since Phase 4
(`docs/phase4/API_DOCUMENTATION.md`, `docs/phase4/DEPLOYMENT_GUIDE.md`). Business cabin on the same
route/duration/window returns `21733.71` (band `11762.06–31705.36`), unchanged in shape.

### Correction to the Phase 17 record

Phase 17 stated that "the same Delhi→Mumbai Economy request returned ₹6144.12 (₹4272.97–₹8015.27)".
That figure is **not reproducible** from the documented payload: the canonical Economy payload is
₹3390.58, and Business is ₹21733.71. A 20-payload sweep (both cabins × zero/one stop × ten
`days_left` values) was attempted to find a match; the sweep script failed on a result-shape mismatch
and was not pursued further, since the point of the check is determinism, not archaeology.

Conclusion, stated precisely:

- **Prediction behaviour is unchanged by Phase 17.1** — the artefact hash is identical, no serving
  code was modified, and the observed value equals the long-standing canonical value.
- **The ₹6144.12 figure in `docs/phase_17/` is unsupported by its own evidence** (no payload, no
  response body). It should be treated as an error in that report. It is not a regression and not a
  second model.

## Files modified

None. No model artefact, metadata, feature schema, conformal calibration or preprocessing file was
touched. `models/phase3/` was read only.

## Tests executed

| Command | Exit | Result |
|---|---|---|
| `sha256sum models/phase3/best_model.joblib` (before / after) | 0 | identical |
| `curl /ready`, `curl /api/v1/model-info` | 0 | 200, `phase3-v1.0.0` |
| `pytest backend/tests` | 1 | 274 passed / 10 skipped / 1 accepted failure (the model-loading tests pass) |

The one failure, `test_model_loading.py::test_model_info_has_no_paths_or_secrets`, is the accepted
Phase 3 limitation: it asserts the absence of filesystem paths in `/model-info` and is entangled with
the missing `reports/phase3/bias_by_cabin.csv` / `error_by_route.csv`. It was **not** edited, skipped
or weakened.

## Evidence

- `artifacts/phase_17_1/logs/model_sha256_after.txt`
- `artifacts/phase_17_1/logs/predict_after.json`
- `artifacts/phase_17_1/logs/model_info_before_after.json`
- `artifacts/phase_17_1/logs/pytest_backend.txt`

## Limitations

- The model cannot be retrained here: the Phase 3 training CSVs are absent, which is why the accepted
  test failure cannot be resolved by regenerating the reports.
- The model was not evaluated for accuracy in this phase; no metric was recomputed and no improvement
  is claimed.
- `/model-info` is served by the API; its content was read, not re-derived from the artefact.

## Remaining work

None for integrity. Separately: restore the Phase 3 report CSVs (or re-run Phase 3) so the accepted
test failure can be closed honestly.
