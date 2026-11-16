# Phase 6 — Advanced End-to-End Integration & Quality Assurance

Evidence-backed QA for the SIH26056 airfare estimation system (Phases 1–5), executed on 2026-11-15 in
this repository. Nothing here was simulated: the database was a real PostgreSQL 16.2 server, API
contract checks ran against five differently-configured uvicorn processes, and browser journeys ran in
Chromium against the PostgreSQL-backed API.

**Decision: READY FOR STAGING** (see `phase_6_final_report.md`). Two areas are blocked by the sandbox,
not by the code: Docker image build/runtime and Firefox/WebKit execution.

> **Environment note.** The sandbox was restored from a checkpoint after the audit ran. Source,
> reports and all evidence below survived; `.venv`, `node_modules`, the PostgreSQL data directory and
> running processes did not (checkpoints exclude rebuildable state). Everything was reinstalled and
> re-verified afterwards on a fresh database cluster: `tsc` clean, 42 frontend tests, production build
> ✓, 110 backend tests (including the 8 PostgreSQL integration tests), 69 Phase 2/3 tests, ruff clean,
> and predictions persisting again. Row counts quoted in the reports (for example "2,111 rows after
> load testing") describe the audit run, not the current cluster.

## Reports

| File | Contents |
|---|---|
| [`architecture_audit.md`](architecture_audit.md) | Layers, request path, coupling, 7 defects, open risks |
| [`api_integration_report.md`](api_integration_report.md) | 41/41 contract checks over 12 OpenAPI paths, degraded modes |
| [`e2e_test_report.md`](e2e_test_report.md) | 5 user journeys, screenshots, error scenarios |
| [`postgresql_verification.md`](postgresql_verification.md) | Real PG 16.2, the Alembic DDL bug, 20-point checklist |
| [`docker_verification.md`](docker_verification.md) | Config verified, build/run BLOCKED with exact errors |
| [`security_audit.md`](security_audit.md) | ruff/bandit/pip-audit/npm audit, 10 findings by severity |
| [`performance_report.md`](performance_report.md) | Locust 1–50 users, percentiles, CPU/RSS, bottleneck analysis |
| [`accessibility_report.md`](accessibility_report.md) | axe 109 nodes → 0 violations, manual keyboard/heading checks, cross-browser status |
| [`regression_test_report.md`](regression_test_report.md) | 262 tests, coverage 93.6 %, added tests, defect coverage |
| [`ci_cd_documentation.md`](ci_cd_documentation.md) | `.github/workflows/ci.yml` jobs, local equivalents, gaps |
| [`release_readiness_checklist.md`](release_readiness_checklist.md) | 19 gates with evidence or explicit blocker |
| [`known_limitations.md`](known_limitations.md) | ML/data + technical limitations with owners |
| [`phase_6_final_report.md`](phase_6_final_report.md) | Fixed 12-section final report and release decision |

## Machine-readable evidence (`evidence/`)

- `api_contract_results.json` / `.xml` — 41 checks, per-check status, request ids
- `junit_backend.xml` (110), `junit_phase23.xml` (69), `coverage-backend.xml` (93.6 % lines)
- `axe_results.json` — per-route violations, passes, incomplete
- `responsive.json` — 21 overflow measurements, `accessibility_manual.json` — keyboard/semantics
- `load/u{1,5,10,25,50}_stats.csv`, `load/summary.csv|.json`, `load/resource_sample_50u.json`
- `ruff.txt`, `bandit.txt|.json`, `pip_audit.txt|.json`, `npm_audit.txt|.json`, `secret_scan.txt`
- `docker.txt` (compose config + daemon errors), `cross_browser.txt` (engine launch failures)

Screenshots (`screenshots/`): journeys 1–4 states, drawer/pagination, backend-down/db-down/empty
history, malformed response, and responsive captures at 390×844, 768×1024, 1440×900.

## Reproducing the whole phase

```bash
# 1. PostgreSQL (bundled binaries, no root)
PGBIN=./.venv/lib/python3.12/site-packages/pgserver/pginstall/bin
$PGBIN/pg_ctl -D /tmp/pgdata_phase6 -o "-h 127.0.0.1 -p 5433 -k /tmp/pgdata_phase6" -l /tmp/pg_phase6.log start

# 2. Tests
./.venv/bin/pytest tests -q
TEST_POSTGRES_URL="postgresql+psycopg2://airfare:airfare@127.0.0.1:5433/airfare_test" \
  ./.venv/bin/pytest backend/tests -q --cov=backend.app
cd frontend && npx tsc --noEmit && npx vitest run && npm run build && cd ..

# 3. API contract (five instances: main, rate-limited, api-key, db-down, model-down)
bash qa/start_servers.sh start && ./.venv/bin/python qa/api_contract.py && bash qa/start_servers.sh stop

# 4. Failure journeys against the UI proxy (Vite on :3000 → :8010)
bash qa/restart_api.sh pg|nodb|emptydb|down

# 5. Load
bash qa/restart_api.sh pg && bash qa/run_load.sh 30s
```

## What changed in the codebase during Phase 6

| File | Change |
|---|---|
| `backend/alembic/env.py` | Explicit commits around the advisory lock — fixes silent DDL loss on PostgreSQL |
| `backend/app/core/middleware.py` | API key compared with `secrets.compare_digest` |
| `backend/tests/test_postgres_integration.py` | New 8-test PostgreSQL suite (skips without `TEST_POSTGRES_URL`) |
| `frontend/src/lib/api/endpoints.ts` | Runtime response guards (`INVALID_RESPONSE`), `/ready` accepts 503 as data |
| `frontend/src/components/ui/ErrorBoundary.tsx` | New boundary so a render error is recoverable |
| `frontend/src/components/predict/PredictionForm.tsx` | Normalises both error envelopes onto the offending field |
| `frontend/src/pages/HistoryPage.tsx` | Drawer closes on `Escape`, focus enters the panel |
| `frontend/src/pages/ResultsPage.tsx` | Guards rehydrated state against a missing prediction |
| `frontend/src/index.css` | `ink-400` → `#5f6d84` for WCAG AA contrast |
| `qa/*` | Contract suite, server orchestration, Locust profile, load runner |
| `.github/workflows/ci.yml` | New pipeline (lint, tests, PostgreSQL, frontend, docker build) |

Model artifacts, features, endpoints and API contracts were **not** changed.
