# Phase 25 — Performance and Safety

## Performance

| Concern | Design | Measured |
| --- | --- | --- |
| Evidence build | one script, reuses the prepared Phase 24 cache, no re-preprocessing | ~44 s end-to-end (36 s on the first run without cache warm-up) |
| Prediction path | no retraining, no per-request model load; one dictionary lookup chain | prediction unchanged (~tens of ms, API log `duration_ms` in single digits for reliability routes) |
| Reliability API | artifacts loaded once at start-up, served from memory as immutable copies | `duration_ms` ≈ 1–2 ms per endpoint in the server log |
| Model loading | only the already-active Phase 3 model; `models/phase25/**` is never loaded by the serving path | asserted by design and by tests |
| Response size | routes limited to 50 by default (max 500); segments `limit` capped | route payload ≈ 30 rows; segments page-bounded |

Caching strategy: static precomputed summaries (the artifacts) plus in-process memoization at
start-up. There is no cache invalidation problem because evidence only changes when the build is
re-run, which is accompanied by an `EVIDENCE_VERSION` bump.

## Safety controls

- **Read-only evidence.** `assert_isolated_path()` refuses writes outside
  `artifacts/phase_25/` and `models/phase25/`, and refuses `models/phase3/best_model.joblib`
  explicitly.
- **Hash guard.** The build verifies the active model SHA-256 before writing anything; a mismatch
  raises `ReliabilityError`.
- **No arbitrary paths.** The API never accepts a path, a model name or a file selector.
- **No sensitive paths exposed.** Responses reference repository-relative identifiers only.
- **Missing artifacts.** Reliability endpoints return `503` with a typed error; predictions still
  succeed with `reliability: null`.
- **Missing segment.** Predictions still succeed; category becomes `INSUFFICIENT_EVIDENCE` with
  a warning.
- **Database untouched.** Phase 25 performs no writes to any store; prediction history continues
  to be written by the existing service as before.
- **Experimental isolation.** `models/phase25/experiments/p25_cabin_business/model.joblib` is
  recorded but never imported by application code.
- **No credentials.** Nothing in Phase 25 adds a secret, token or external endpoint.

## Resource use

| Item | Size |
| --- | --- |
| `artifacts/phase_25/` (all JSON + CSV) | ~90 KB |
| `models/phase25/calibration/conformal_v1.json` | < 5 KB |
| `models/phase25/experiments/p25_cabin_business/model.joblib` | experimental model, not served |

## Operational notes

- Re-running the build overwrites Phase 25 artifacts only; it is idempotent for the same inputs.
- A new threshold or rule change requires bumping `EVIDENCE_VERSION` and re-running the build.
- The API binds to `127.0.0.1:8011` in development; no deployment was performed in this phase.
