# Phase 20 — Backend and Frontend Regression

## Commands and results

| Check | Command | Result |
|---|---|---|
| Phase 20 dedicated | `pytest backend/tests/test_phase20_optimization.py -q` | **17 passed** (exit 0) |
| Full backend | `pytest backend/tests -q` | **363 passed, 10 skipped, 1 failed** (exit 1) |
| Phase 18 dedicated | `pytest backend/tests/test_phase18_batch.py -q` | **37 passed** (exit 0) |
| Phase 19 dedicated | `pytest backend/tests/test_phase19_explanations.py -q` | **35 passed** (exit 0) |
| Frontend tests | `npm run test:run` | **72 passed / 12 files** (exit 0) |
| TypeScript | `npm run typecheck` | **passed** (exit 0) |
| Production build | `npm run build` | **passed**, Vite built in 762 ms (exit 0) |
| Playwright E2E | `npx playwright test` | **18 passed** (exit 0) |

All commands ran with `PYTHONPATH="." PYTHONIOENCODING=utf-8`; logs are in
`artifacts/phase_20/logs/`.

## The one backend failure is pre-existing and documented

`backend/tests/test_model_loading.py::test_model_info_has_no_paths_or_secrets` fails because
`/api/v1/model-info` returns an empty `known_weaknesses` list.

Root cause: `ModelService._known_weaknesses()` reads two optional Phase 3 report files,
`reports/phase3/bias_by_cabin.csv` and `reports/phase3/error_by_route.csv`. Neither exists in this
workspace; `reports/phase3/` contains only `diagnostics.json`, `feature_importance_summary.json`,
`figures/`, `shap_status.json` and `uncertainty.json`. The method logs a warning and returns `[]`, while
the test expects a Hyderabad–Bangalore weakness string.

This failure was present before Phase 20, is not caused by Phase 20, and was **not hidden, skipped or
weakened**. Fixing it would require either restoring the missing Phase 3 CSV artifacts or changing the
test/API contract, both outside this phase's scope.

## Skipped tests

10 tests are skipped by existing environment guards. PostgreSQL, Redis, Docker and Caddy are not
available in this workspace; their tests were not forced or claimed as passing.

## Phase 18 regression

- 37/37 Phase 18 batch tests pass.
- Phase 20 adds a real CSV upload → validation → prediction → results smoke test; it passes.
- No Phase 18 source file was modified.
- Batch limits, template, upload, results, search and export paths are unchanged.

## Phase 19 regression

- 35/35 Phase 19 explanation tests pass.
- Phase 20's explanation regression confirms the canonical estimate, SHAP reconciliation and exact
  disclaimer.
- Frontend ExplainPage and Playwright explanation journeys pass.

## Test counts summary

- Backend: **363 passed / 10 skipped / 1 known failure** out of 374 collected.
- Dedicated Phase 20: **17 passed**.
- Frontend: **72 passed**.
- E2E: **18 passed**.
- Phase 18 focused: **37 passed**.
- Phase 19 focused: **35 passed**.

The full backend total includes the 17 new Phase 20 tests and the 37 Phase 18 / 35 Phase 19 tests.
