# Phase 19 — Testing

## Commands and results

| Suite | Command | Result |
|---|---|---|
| Phase 19 backend | `pytest backend/tests/test_phase19_explanations.py -q` | **35 passed**, 5 warnings, 6.27 s |
| Full backend | `pytest backend/tests -q` | **346 passed, 10 skipped, 1 failed**, 153.00 s |
| Frontend unit | `cd frontend && npm run test:run` | **72 passed** (12 files), 10.05 s |
| Frontend typecheck | `cd frontend && npm run typecheck` | exit 0 |
| Frontend build | `cd frontend && npm run build` | exit 0, 2671 modules |
| Playwright E2E | `cd qa && npx playwright test` | **18 passed**, 42.1 s |
| Live acceptance checks | `python artifacts/phase_19/scripts/verify_phase19.py` | **68 checks, 0 failures** |
| Bandit | `bandit -q -r backend/app` | 0 findings |
| npm audit (prod) | `npm audit --omit=dev` | 0 vulnerabilities |

Environment: Python from `.venv`, Node 26.13.1, npm 11.20.0, Chromium 1255. The API ran at
`127.0.0.1:8011` and Vite at `127.0.0.1:5175` for E2E.

## Pre-existing full-backend failure

`backend/tests/test_model_loading.py::test_model_info_has_no_paths_or_secrets` fails because the
`/api/v1/model-info` response has no “Hyderabad” entry in `known_weaknesses`. The weakness text is
built from Phase 3 report CSVs (`reports/phase3/bias_by_cabin.csv`, `error_by_route.csv`) that are
absent in this workspace. The failure is unrelated to Phase 19 and remains visible and unedited.

This matches the Phase 18 handover (“311 passed, 10 skipped, 1 pre-existing failure”); the suite has
since grown to 346 passing tests.

## Coverage of the Phase 19 behaviour

`backend/tests/test_phase19_explanations.py` (35 tests) covers:

- canonical prediction/baseline/contribution reconciliation;
- exact disclaimer and deterministic-template marker;
- feature catalog completeness and derived labels;
- top-k and omitted remainder;
- batch order, row limit and per-row errors;
- assistant intents, grounding, refusal and determinism;
- Phase 18 row explanation endpoint;
- sanitized public errors (no path leakage);
- health/limits.

Frontend tests cover the Phase 19 endpoint/body, rendered values, reconciliation, prose, exact
disclaimer, empty/loading/error states, assistant success, unsupported refusal and error handling.

The E2E spec drives the real UI against the real model: predict → explain, canonical values,
additivity, prose, exact disclaimer, grounded answer, unsupported refusal, refresh, empty state and
batch reachability. The auto fixture fails a test on any console error, page crash, failed request
or 5xx response.

## Live acceptance verification

`artifacts/phase_19/evidence/prediction_explanation_verification.json` records 68 checks:

- 4 scenarios × 10 checks (feature count/set/uniqueness, omitted zero, additivity, reconciliation,
  disclaimer, deterministic marker, transformed count);
- catalog counts, tolerance and disclaimer;
- 3 assistant intents × 3 checks + unsupported + live-fare refusal;
- 10-row batch count/order/success;
- model hash/size and canonical estimate/lower/upper bounds;
- no path/secret leakage.

## Not tested / not available

- PostgreSQL, Redis, Docker and Caddy are not installed here; the persistence path used SQLite.
- The root `pytest tests` directory cannot collect (`ModuleNotFoundError: pandera`); backend tests
  were run from `backend/tests` as in Phase 18.
- No load test beyond the bounded batch benchmark.
- No accessibility audit beyond the existing responsive checks and semantic assertions.
