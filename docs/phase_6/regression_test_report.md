# Phase 6 — Regression Test Report

Every number below comes from a command that was executed in this environment on 2026-11-15.
Machine-readable output: `docs/phase_6/evidence/junit_backend.xml`, `junit_phase23.xml`,
`coverage-backend.xml`, `api_contract_results.xml`.

## 1. Suites and results

| Suite | Command | Result | Artifact |
|---|---|---|---|
| Phase 2 + 3 gates | `./.venv/bin/pytest tests -q` | **69 passed** | `junit_phase23.xml` |
| Phase 4 backend (incl. PostgreSQL integration) | `TEST_POSTGRES_URL=… ./.venv/bin/pytest backend/tests -q` | **110 passed** (102 + 8 PG) | `junit_backend.xml` |
| PostgreSQL integration only | `pytest backend/tests/test_postgres_integration.py -q` | **8 passed** (skips without `TEST_POSTGRES_URL`) | inside `junit_backend.xml` |
| Frontend unit/component | `cd frontend && npx vitest run` | **42 passed** in 8 files | console |
| TypeScript | `cd frontend && npx tsc --noEmit` | **0 errors** | console |
| Production build | `cd frontend && npm run build` | **✓ built** (≈ 0.7–2.7 s across runs) | `frontend/dist` |
| API contract | `./.venv/bin/python qa/api_contract.py` | **41 / 41 passed** | `api_contract_results.json/.xml` |
| Lint | `./.venv/bin/ruff check backend qa` | **clean** | `ruff.txt` |
| Backend coverage | `pytest backend/tests --cov=backend.app` | **93.6 % lines** (1102 statements, 71 missed) | `coverage-backend.xml` |

Totals: **262 automated tests executed and passing** (69 + 110 + 42 + 41), 0 failures, 0 errors,
0 skipped in the runs where the required infrastructure existed (the PG suite reports *skipped* when
`TEST_POSTGRES_URL` is absent, which is honest but is why CI provisions a `postgres` service).

## 2. Coverage detail (backend)

| Module | Coverage |
|---|---|
| `services/model_service.py` | 90 % |
| `services/prediction_service.py` | 92 % |
| `services/explanation_service.py` | 87 % |
| `database/repository.py` | 92 % |
| `database/connection.py` | 93 % |
| `utils/validators.py` | 87 % |
| **Total** | **94 % statement coverage in the pytest summary (93.6 % from the XML), 17 files at 100 %** |

Branch coverage was not enabled (`--cov-branch` off), so `branch-rate: 0.0` in the XML means
"not measured", not "no branches covered".

Frontend coverage was **not generated** (`@vitest/coverage-v8` is not installed); component tests
assert behaviour, not percentages.

## 3. Tests added in Phase 6 (all meaningful, none to inflate counts)

| Test | File | Why |
|---|---|---|
| PostgreSQL migration actually persists DDL, schema types, constraints, unique `request_id`, tz-aware timestamps, numeric round-trip, rollback, 20-thread concurrency, concurrent `alembic upgrade` (8 tests) | `backend/tests/test_postgres_integration.py` | Caught and now guards the critical Alembic commit bug |
| Form normalises `details.fields[]` schema errors onto the offending input | `frontend/src/components/predict/PredictionForm.test.tsx` | Regression test for D2 |
| Form rejects a 200 response that does not match the contract | same file | Regression test for D3 |
| `ErrorBoundary` shows a recoverable screen, renders children normally, recovers on retry (3 tests) | `frontend/src/components/ui/ErrorBoundary.test.tsx` | Regression test for the blank-page defect |
| History drawer closes with Escape | `frontend/src/pages/HistoryPage.test.tsx` | Regression test for D6 |

No test was skipped, weakened, or excluded to obtain a green run. Two pre-existing tests were left
untouched but their expectations were re-verified against the new behaviour.

## 4. Defects fixed with regression coverage

| Defect | Fix | Regression test |
|---|---|---|
| Alembic DDL silently discarded on PostgreSQL | explicit commits around the advisory lock (`backend/alembic/env.py`) | 8 PG tests (needs a real server; CI provides one) |
| Two error envelopes not both handled by the form | `extractFieldIssues()` | form test with `details.fields[]` |
| Blank page on malformed 200 response | response guards + `ErrorBoundary` + `ResultsPage` guard | form contract test, 3 boundary tests |
| `/ready` 503 discarded by the client | `api.readiness` accepts 200/503 | covered by the E2E DB-down journey (no unit test; the behaviour is a fetch option) |
| WCAG contrast failure on all pages | token `ink-400` → `#5f6d84` | axe re-run (0 violations) |
| Drawer ignored Escape | keydown handler + focus into panel | `HistoryPage` Escape test |
| API key compared with `!=` (timing) | `secrets.compare_digest` | existing 401/200 auth tests + contract suite |

## 5. Cross-checks that were not automated

- No visual regression snapshots (no baseline image store).
- No mutation testing.
- Frontend tests use MSW for transport-level mocking; the real integration is covered by the 41-check
  contract suite and the browser journeys, not by component tests.

## 6. Reproduce everything

```bash
./.venv/bin/pytest tests -q --junitxml=docs/phase_6/evidence/junit_phase23.xml
TEST_POSTGRES_URL="postgresql+psycopg2://airfare:airfare@127.0.0.1:5433/airfare_test" \
  ./.venv/bin/pytest backend/tests -q --junitxml=docs/phase_6/evidence/junit_backend.xml \
  --cov=backend.app --cov-report=xml:docs/phase_6/evidence/coverage-backend.xml
cd frontend && npx tsc --noEmit && npx vitest run && npm run build && cd ..
./.venv/bin/ruff check backend qa
bash qa/start_servers.sh start && ./.venv/bin/python qa/api_contract.py && bash qa/start_servers.sh stop
```
