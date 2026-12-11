# Phase 17 — Automated QA & Full Regression Report

Every number below is from a command run on this machine during Phase 17, with its exit status. Nothing
was skipped to obtain a green result, and no test was weakened.

## 1. Backend

### 1.1 Before the Phase 17 changes (baseline re-verification)

```bash
export PYTHONPATH="." PYTHONIOENCODING=utf-8
./.venv/Scripts/python.exe -m pytest backend/tests -q -rs
```

| Metric | Value |
|---|---|
| Passed | **244** |
| Skipped | **10** |
| Failed | **1** |
| Duration | 148.52 s |
| Exit status | **1** |

### 1.2 After the Phase 17 changes (4 new hardening tests)

```bash
./.venv/Scripts/python.exe -m pytest backend/tests -q -rs   # → artifacts/phase_17/logs/phase17_backend_pytest_after.txt
```

| Metric | Value |
|---|---|
| Passed | **248** |
| Skipped | **10** |
| Failed | **1** |
| Duration | 57.11 s |
| Exit status | **1** |

The +4 are the new tests in `backend/tests/test_phase17_hardening.py` (documentation gate: dev 200,
production 404, production opt-in 200, production-without-key still raises).

### 1.3 Targeted run

```bash
pytest backend/tests/test_phase17_hardening.py backend/tests/test_phase14_alerts.py -q
→ 20 passed in 22.33s   exit 0
```

### 1.4 The accepted failure (unchanged, intentionally not fixed)

```text
FAILED backend/tests/test_model_loading.py::test_model_info_has_no_paths_or_secrets
  backend/tests/test_model_loading.py:49: AssertionError
```

It asserts that `GET /api/v1/model-info` contains no filesystem paths **and** encodes the expected
Hyderabad–Bangalore weakness statement. The first half passes (no paths are exposed, re-checked by hand);
the second half does not hold for this artifact's metadata shape. Removing or relaxing it is prohibited by
the Phase 17 rules, so it stays red and is reported as red.

### 1.5 The 10 skips (all PostgreSQL)

| File | Count | Reason |
|---|---:|---|
| `test_postgres_integration.py` | 8 | `TEST_POSTGRES_URL is not set (no PostgreSQL server available)` |
| `test_phase9_schema.py` | 2 | same |

No PostgreSQL server, no container runtime → these cannot be run here. They are **not** counted as passes.

### 1.6 Suite not run

`pytest tests` (the Phase 2/3 training suite at the repository root) fails at **collection** with
`ModuleNotFoundError: No module named 'pandera'`. `pandera` is declared in `requirements.txt` and pinned in
`requirements.lock.txt` but is absent from both `.venv` and `.venv312`. Installing it would pull a newer
`pydantic`/`pydantic-core` into the environment the frozen Phase 3 pipeline depends on, which Phase 17
forbids. Recorded as **not run**, not as passed. See `DEPENDENCY_AUDIT_REPORT.md`.

## 2. Frontend

```bash
cd frontend && npm run test:run     # → artifacts/phase_17/logs/frontend_phase17.txt
```

| Check | Command | Result |
|---|---|---|
| Unit tests | `npm run test:run` | **64 passed / 64**, 11 files, 12.14 s, **exit 0** |
| Typecheck | `npm run typecheck` (`tsc -b --noEmit`) | no diagnostics, **exit 0** |
| Production build | `npm run build` | built in 1.07 s, **exit 0** |

Largest chunks: `index` 379.21 kB (gzip 123.76), `ExplainPage` 374.74 kB (gzip 108.09), `schema`
123.95 kB (gzip 37.57); route chunks 11–15 kB each.

The `AdvicePage.test.tsx` `selectOptions` flake seen in an earlier phase did not reproduce: 64/64 in this
run.

## 3. Browser E2E (Playwright)

```bash
cd qa && npx playwright test   # → 14 passed (38.4s), exit 0
```

| # | Journey | Result |
|---:|---|---|
| 1 | prediction → results → explainability (happy path) | ok |
| 2 | rejects an incomplete form without calling the API | ok |
| 3 | history lists stored estimates including the one just made | ok |
| 4 | buy now vs wait returns a decision for a quoted fare | ok |
| 5 | fare calendar compares booking windows and labels the axis | ok |
| 6 | route optimizer ranks candidates, never presents a connecting option as bookable | ok |
| 7 | anomaly detection scores a fare and states it is not fraud detection | ok |
| 8 | smart alerts create / pause / resume / delete through the UI | ok |
| 9 | eco intelligence with provenance and assumptions | ok |
| 10 | model information publishes metrics, limitations and caveats | ok |
| 11 | every required page reachable from the sidebar and survives a refresh | ok |
| 12 | tablet portrait 834×1112: no horizontal overflow | ok |
| 13 | mobile 390×844: navigation dialog reaches the pages | ok |
| 14 | mobile 390×844: forms usable, document does not overflow | ok |

Browser: packaged Chromium, real frontend on `127.0.0.1:5175`, real API on `127.0.0.1:8011`, real SQLite.
No API response was faked for the E2E run.

## 4. Integration checks (live, after the hardening changes and an API restart)

`artifacts/phase_17/logs/smoke_after_hardening.txt` — 23 requests, **23 × 200, zero non-200**:

```text
GET  /                   200      POST /api/v1/predict          200
GET  /health             200      POST /api/v1/predict/explain  200
GET  /ready              200      POST /api/v1/advice           200
GET  /docs               200      POST /api/v1/fare-calendar    200
GET  /openapi.json       200      POST /api/v1/anomalies/detect 200
GET  /api/v1/airlines    200      POST /api/v1/eco/estimate     200
GET  /api/v1/cabins      200      POST /api/v1/routes/optimize  200
GET  /api/v1/stops       200
GET  /api/v1/routes      200
GET  /api/v1/model-info  200
GET  /api/v1/predictions 200
GET  /api/v1/alerts      200
GET  /api/v1/notifications 200
GET  /api/v1/anomalies/history 200
GET  /api/v1/anomalies/summary 200
GET  /api/v1/eco/methodology   200
```

Earlier 30-route smoke (pre-change) in `artifacts/phase_17/smoke_phase17.txt` additionally proved:
intentional 404s on unknown paths, `422` validation envelope, `413` on a 40,158-byte body,
`X-Request-ID` echo, no `Access-Control-Allow-Origin` for an unknown origin and the configured origin
allowed, and alert create/evaluate/delete 200/204.

Additional focused probes:

| Probe | Result |
|---|---|
| Auth, isolated instance with `API_KEY` | history: no key **401**, wrong key **401**, correct key **200** |
| Rate limit, isolated instance `RATE_LIMIT_PER_MINUTE=3` | 200, 200, 200, **429**; `/predictions` also 429 |
| Readiness after restart | `/ready` 200, model `loaded: true`, `version_match: true`, DB `ok` |
| Prediction determinism across the change | ₹6144.12 before and after (same inputs) |

## 5. Static analysis

| Check | Result |
|---|---|
| `bandit -r backend/app` before | 1 high (`B324` SHA-1) + 1 low (`B101` assert) |
| `bandit -r backend/app` after | **0 issues** |
| `pip-audit --path .venv/Lib/site-packages` | no known vulnerabilities, exit 0 |
| `pip-audit -r backend/requirements.txt` | **blocked** — TLS interception (`self-signed certificate in certificate chain`) |
| `npm audit` frontend / qa | 0 / 0 vulnerabilities |
| Model SHA-256 | unchanged: `da384bc6…6f4` |

## 6. Totals

| Category | Passed | Failed | Skipped | Not run |
|---|---:|---:|---:|---|
| Backend API suite | 248 | 1 (accepted) | 10 | root `tests/` suite (collection error: `pandera`) |
| Frontend unit | 64 | 0 | 0 | — |
| TypeScript typecheck | 1 check | 0 | — | — |
| Production build | 1 check | 0 | — | — |
| Playwright E2E | 14 | 0 | 0 | — |
| Live route sweep | 23 | 0 | — | — |
| PostgreSQL integration | 0 | 0 | 10 | all (no server) |

**The suite is not fully green and is not reported as such:** one accepted backend failure and ten
PostgreSQL skips remain, exactly as in the baseline.

## 7. Evidence index

- `artifacts/phase_17/logs/phase17_backend_pytest.txt` — baseline 244/10/1
- `artifacts/phase_17/logs/phase17_backend_pytest_after.txt` — 248/10/1
- `artifacts/phase_17/logs/frontend_phase17.txt` — vitest, tsc, build, playwright
- `artifacts/phase_17/logs/smoke_after_hardening.txt` — 23 × 200
- `artifacts/phase_17/smoke_phase17.txt` — 30-route smoke with 413/422/CORS
- `artifacts/phase_17/logs/bandit_backend.txt`, `bandit_backend_after.txt`
- `artifacts/phase_17/logs/pip_audit_installed.txt`, `pip_audit_requirements.txt`
- `artifacts/phase_17/logs/auth_ratelimit_probe.txt`, `ratelimit_count_probe.txt`
- `artifacts/phase_17/logs/bench_phase17.txt`, `profile_optimizer_phase17.txt`

## 8. Limitations

- No coverage percentage was produced (no `pytest-cov`/`vitest --coverage` run), so "tested" here means
  "exercised by the named tests", not a coverage figure.
- No PostgreSQL, Docker, Caddy or Redis verification exists in any row above.
- E2E ran against a development build (Vite dev server), not the production bundle served by nginx.

## 9. Remaining work

Fix the accepted assertion only if the underlying model-info expectation is renegotiated with the model
owner; install `pandera` in an isolated environment to run the Phase 2/3 suite; run the ten PostgreSQL tests
against a disposable cluster; add coverage reporting to CI.
