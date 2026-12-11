# 05 — Model Integrity

## Scope

Confirmation that the Phase 3 artefact is byte-identical after this phase, that it still loads, and
that prediction behaviour is unchanged. Nothing about accuracy or improvement.

## Expected and measured

| Item | Value |
|---|---|
| Expected SHA-256 | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` |
| Measured at phase start | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` |
| Measured at phase end | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` |
| Byte-identical | **Yes** |
| Model version metadata | `phase3-v1.0.0`, Random Forest (`bagging`), 20 features |
| Loads | Yes — `/ready` 200, `/health` 200, `/api/v1/model-info` 200 |

## Canonical prediction (unchanged)

Request:

```json
{"airline":"IndiGo","source_city":"Delhi","destination_city":"Mumbai","duration":2.17,
 "stops":"zero","days_left":15,"cabin":"Economy"}
```

Response: `estimated_fare 3390.58`, `lower_bound 1519.43`, `upper_bound 5261.73`.

This matches Phase 17.1 and the Phase 4 documentation for the same payload. (Phase 17's "₹6144.12 for
the same request" remains unreproducible and was already recorded as a Phase 17 documentation error in
Phase 17.1; it is not a second model and not a regression.)

## Work performed

1. Computed the hash before and after all Phase 17.2 work (probes, suites, scans, E2E).
2. Loaded the model through the running API and read `/model-info` metadata.
3. Ran the canonical prediction and compared it with the recorded value.
4. Confirmed no file under `models/` was written: this phase modified no source file at all, and the
   only writes were new documents and logs under `docs/phase_17_2/` and `artifacts/phase_17_2/`.

## Files modified

None under `models/`. No retraining, replacement, hyper-parameter, feature-order or preprocessing change.

## Tests executed

| Command | Exit | Result |
|---|---|---|
| `sha256sum models/phase3/best_model.joblib` | 0 | expected hash |
| `curl /ready`, `/health`, `/api/v1/model-info` | 0 | 200 / 200 / 200 |
| `pytest backend/tests` | 1 | 274 passed (model-loading tests pass), 10 skipped, 1 accepted failure |

## Evidence

- `artifacts/phase_17_2/logs/model_sha256.txt`
- `artifacts/phase_17_2/logs/prediction.txt`
- `artifacts/phase_17_2/logs/smoke_routes.txt`

## Limitations

- The accepted `test_model_info_has_no_paths_or_secrets` failure persists (missing Phase 3 report CSVs).
- No accuracy metric was recomputed; nothing is claimed about model quality.

## Remaining work

None for integrity.
