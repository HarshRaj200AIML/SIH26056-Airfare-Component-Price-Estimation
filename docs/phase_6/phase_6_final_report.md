# Phase 6 — Final Report
## Advanced End-to-End Integration & Quality Assurance — SIH26056 Airfare Component Price Estimation

Date: 2026-11-15 · Repository state: Phase 1–5 implementation, extended in place · No model retrained,
no feature added, no endpoint removed.

---

## Executive Summary

Phase 6 audited and exercised the existing Phase 1–5 system end to end: architecture, API contract,
PostgreSQL, containers, browser journeys, security, performance, accessibility, CI and release
readiness. **262 automated tests passed with 0 failures** (69 Phase 2/3, 110 backend including 8
PostgreSQL integration tests, 42 frontend, 41 API-contract checks), plus 5 browser journeys and 21
responsive measurements.

Seven defects were found and fixed, one of them production-blocking: **Alembic reported a successful
migration while PostgreSQL silently discarded every DDL statement**, because the advisory lock opened
an implicit SQLAlchemy transaction. That would have shipped an API that "starts fine" and fails on the
first write. The others were a frontend error-shape mismatch, a blank page on any contract-violating
response, a discarded `/ready` 503, a WCAG contrast failure on 109 nodes, a drawer that ignored
`Escape`, and a non-constant-time API-key comparison.

Two areas are **BLOCKED by the sandbox**, not by the code: Docker image build/runtime (no access to
the Docker daemon, no privilege escalation) and Firefox/WebKit execution (browser system libraries
missing). Both are documented with exact errors and reproducible commands.

**Decision: READY FOR STAGING.** Not production — user isolation, distributed rate limiting, verified
containers and cross-browser evidence are still missing.

---

## Environment

| Item | Value |
|---|---|
| OS | Linux kernel 6.1.102, Ubuntu 24.04 userland (containerised, `NoNewPrivs: 1`) |
| CPU / RAM | 8 vCPU, 15 GiB total (13 GiB available); 52 GB free disk |
| Python | 3.12.3 (`.venv`) |
| Node / npm | 26.13.0 / 11.20.0 |
| Database | PostgreSQL **16.2** (`pgserver` binaries), `127.0.0.1:5433`; SQLite for dev paths |
| Docker | client 29.1.3, Compose 2.40.3 — **daemon not accessible** |
| Browsers | Chromium via Cloud browser panel; Playwright Chromium/Firefox/WebKit cannot launch |
| Model | Random Forest `phase3-v1.0.0`, test MAE ₹2,613.28, R² 0.9531, 80 % conformal intervals (81.92 % measured) |

---

## Test Results

| Suite | Executed | Passed | Failed | Blocked | Skipped |
|---|---:|---:|---:|---:|---:|
| Phase 2/3 regression (`pytest tests`) | 69 | 69 | 0 | 0 | 0 |
| Backend (`pytest backend/tests`) | 110 | 110 | 0 | 0 | 0 |
| ↳ PostgreSQL integration | 8 | 8 | 0 | 0 | 0 (skips only without `TEST_POSTGRES_URL`) |
| Frontend (`vitest`) | 42 | 42 | 0 | 0 | 0 |
| API contract (`qa/api_contract.py`) | 41 | 41 | 0 | 0 | 0 |
| Browser E2E journeys | 5 | 5 | 0 | 0 | 0 |
| axe-core scans (7 routes) | 7 | 7 (0 violations after fix) | 0 | 0 | 3 "incomplete" → manual pass |
| Responsive measurements | 21 | 21 | 0 | 0 | 0 |
| Load scenarios | 5 | 5 (0 request failures) | 0 | 0 | 0 |
| Docker build / runtime | — | — | — | **BLOCKED (daemon)** | — |
| Firefox / WebKit | — | — | — | **BLOCKED (libraries)** | — |

TypeScript: 0 errors · production build: ✓ · ruff: clean · bandit: 0 issues / 34 files ·
npm audit: 0 vulnerabilities · backend line coverage: 93.6 %.

---

## Integration Results

Real Chromium sessions against the PostgreSQL-backed API:

1. **Prediction** — dashboard → form → submit captured a real `POST /api/v1/predict` **200**; the page
   showed **₹3,390.58** with interval **₹1,519.43 – ₹5,261.73**, disclaimer, model version and a
   "stored in history" badge; **0 console errors**.
2. **Explainability** — real `POST /predict/explain` 200; 12 SHAP contributions rendered as chart (12
   bars) + table (12 rows); the page printed `₹21,047.50 + ₹1,868.51 − ₹19,053.23 = ₹3,862.78 ✓`, and
   the API-level additivity delta was **₹0.00**.
3. **History** — 25 rows, `1–25 of 56 records` at run time, page size 10 with `?limit=10&offset=10`
   paging, detail drawer, 404 error panel for id 99999999, API key stored locally and sent only on
   history requests.
4. **Error handling** — backend stopped, database redirected to a closed port, empty database,
   invalid form, identical origin/destination, 26 s timeout, and a malformed 200 response were all
   tested against **real** server states; every one produced a comprehensible UI message.
5. **Responsive** — 0 px horizontal overflow on all 7 routes at 390×844, 768×1024 and 1440×900.

---

## Database Results

**SQLite:** unchanged development path; Phase 4 tests (102) pass on it.

**PostgreSQL (separate status):** verified on a real 16.2 server — connection, engine, pooling,
migration from empty, upgrade to `0001_create_prediction_history`, downgrade→upgrade, 15-column table,
4 indexes (PK, unique `request_id`, `airline`, `created_at`), 2 CHECK constraints, tz-aware timestamps,
exact `numeric` round-trips, persistence and retrieval, pagination, rollback leaving no row,
20-thread concurrent writes with no leaked connections, and serialised concurrent migrations.
Database-down behaviour is graceful: `/predict` still returns 200 with `persisted:false`, `history`
returns 503, `/ready` 503, `/health` degraded.

**Critical fix:** `backend/alembic/env.py` now commits after acquiring and after releasing the
advisory lock. Without it, PostgreSQL discarded all DDL while Alembic exited 0.

---

## Container Results

- **Configuration: PASS.** `docker compose config` interpolates cleanly once `POSTGRES_PASSWORD` is
  supplied; it *fails fast* when it is not (no hardcoded credentials). Compose defines API +
  PostgreSQL with healthchecks, `depends_on: service_healthy`, a named volume and internal port
  mapping. `backend/Dockerfile` is non-root (uid 10001), has a `/ready` healthcheck and copies model
  artifacts read-only.
- **Image build / runtime: BLOCKED.**
  `permission denied while trying to connect to the Docker daemon socket at unix:///var/run/docker.sock`,
  `NoNewPrivs: 1`, `sudo` unavailable. **No image was built and no container ran.** Service startup,
  dependency ordering, volume persistence, restart policy, logs, graceful shutdown and image size are
  therefore **unverified** and not claimed.
- Missing artifacts: no `frontend/Dockerfile`, no root-level compose file.

---

## Security Results

| Severity | Count | Items |
|---|---:|---|
| CRITICAL | 0 open | (1 critical *defect* fixed: Alembic DDL loss) |
| HIGH | 1 open | Shared API key with a single history namespace — no per-user authorization |
| MEDIUM | 3 | `pyarrow` advisory (not used by the API), in-process rate limiting, no CSP/security headers |
| LOW | 4 | pytest/black advisories (dev-only), API key in `localStorage`, same `<title>` per route (a11y) |
| INFORMATIONAL | 2 | Unsignatured model artifacts; positive finding on required `POSTGRES_PASSWORD` |

Verified controls: 413 on oversize bodies, 18 validation cases, allowlist-based SQL-safe inputs, CORS
allowlist, no stack traces or DSNs in any response (including degraded modes), no `dangerouslySetInnerHTML`
or `eval` in the frontend, no secrets in source, no tracked `.env`, container runs as non-root.
Fixed during this phase: API key now compared with `secrets.compare_digest`.

---

## Performance Results

Measured with Locust against the PostgreSQL-backed API, persistence enabled, 30 s per scenario,
warm-up excluded:

| Users | Throughput | p50 | p95 | p99 | Failures |
|---:|---:|---:|---:|---:|---:|
| 1 | 2.4 /s | 3 ms | 140 ms | 150 ms | 0 |
| 5 | 10.9 /s | 31 ms | 150 ms | 200 ms | 0 |
| 10 | 22.5 /s | 22 ms | 160 ms | 210 ms | 0 |
| 25 | 47.9 /s | 58 ms | 340 ms | 460 ms | 0 |
| 50 | 72.3 /s | 240 ms | 660 ms | 850 ms | 0 |

`POST /predict` at 1 user: **median 35 ms, max 49 ms** — matching the Phase 4 baseline (p50 ≈ 35.4 ms,
p95 ≈ 50.1 ms). `POST /predict/explain` median 140 ms (baseline cold 275 ms; the cached 34 ms path was
not reproduced because the profile randomises inputs). At 50 users the API process used **93 % of one
core** with **flat 352 MiB RSS**; the machine has 8 vCPU, so the bottleneck is the single worker + GIL,
not the database. Total 4,524 requests across all scenarios with **zero errors and zero timeouts**.

---

## Accessibility Results

**Automated (axe-core, WCAG 2.2 AA tag set, 7 routes):** before → 7 violations / **109 nodes**, all
`color-contrast` from one token (`#8494a8`, 3.1:1). After darkening it to `#5f6d84` (5.24:1) →
**0 violations**, 173 rules passing. Three `incomplete` gradient-background checks were reviewed
manually and pass.

**Manual:** `lang="en"`, exactly one `h1` per route with no heading-level skips, skip link as first Tab
stop, visible 2 px focus ring on every interactive element, keyboard-operable form with `aria-invalid`
and alert regions, `role="dialog"`/`aria-modal` drawer that closes on `Escape` (fixed), chart exposed
as `role="img"` with an `aria-label` and an equivalent data table, no colour-only signalling.

**Not claimed:** full WCAG conformance, screen-reader output, and any Firefox/WebKit result. Open:
per-route `<title>` and focus management on navigation.

---

## Defects Fixed

| # | Defect | Root cause | Fix | Regression test |
|---|---|---|---|---|
| D1 | `alembic upgrade head` exits 0 but creates nothing on PostgreSQL | `pg_advisory_lock` opened an implicit SQLAlchemy 2.x transaction, so Alembic's commit never committed | explicit `connection.commit()` after lock/unlock in `backend/alembic/env.py` | 8 PostgreSQL tests, CI asserts the table exists |
| D2 | Schema-level validation errors not attached to any field | Response uses `details.fields[]` for schema errors and `details.field` for category errors; the form read one shape | `extractFieldIssues()` in `PredictionForm` | form test with `details.fields[]` |
| D3 | Blank white page when a 200 response violated the contract | No runtime guard; React unmounted the tree | response guards (`INVALID_RESPONSE`), `ErrorBoundary` around the router, `ResultsPage` state guard | 2 form/boundary tests + browser retest |
| D4 | `/ready` 503 treated as an error, so readiness detail was hidden | client rejected non-2xx | `api.readiness` accepts 200/503 as data | E2E DB-down journey |
| D5 | WCAG 1.4.3 failure on 109 nodes | `ink-400` token at 3.1:1 | token → `#5f6d84` | axe re-run: 0 violations |
| D6 | History drawer ignored `Escape`, focus never entered it | no keydown handler | handler + `tabIndex`/focus on open | Escape test + browser check |
| D7 | API key compared with `!=` | naive equality | `secrets.compare_digest` | existing auth tests + contract suite |

---

## Known Limitations

**ML/data (not fixable here):** no departure date or booking timestamp exists, so calendar/seasonality
is unmodelled and no future-date accuracy may be claimed; no chronological evaluation; test MAE
₹2,613.28 with p90 absolute error ₹7,186.82 and +₹297.78 mean bias; Hyderabad–Bangalore Business is a
known weak route and Business intervals are wide (half-width ₹9,971.65, 78.39 % measured coverage);
no live fares — the corpus is a single 2022 window; intervals are model-error bounds, not fare
guarantees; SHAP values are associational.

**Technical:** no user accounts or per-user history (shared API key); in-process rate limiting; single
worker saturating one core at 50 users; no frontend image; Docker build/runtime unverified; Firefox/
WebKit unverified; no CSP/security headers; `pyarrow` advisory in the offline pipeline; no drift
monitoring; hand-written frontend types; same page title across routes; unbounded history retention.

---

## Deployment Readiness

### **READY FOR STAGING**

Justification, with evidence:

- The application runs correctly end to end against real PostgreSQL: 41/41 API contract checks,
  5/5 browser journeys, 262 passing tests, 0 request failures under 50-user load.
- Failure modes are handled deliberately rather than crashing: database down (predictions still
  served, history explains itself), model missing (503 with a specific code), backend down (offline UI
  with retry), contract violation (error message instead of a blank page), timeout (recoverable).
- The production-blocking migration bug is fixed and guarded by a PostgreSQL test plus a CI assertion.
- Security posture is sound for a single-tenant staging deployment: no secrets in the repo, non-root
  container spec, bounded request sizes, allowlisted inputs, no error disclosure, 0 npm vulnerabilities.

It is **not** ready for production because: history has no per-user authorization (HIGH), rate limiting
is per-process, the container has never been built or run here, Firefox/WebKit are untested, and CSP/
security headers are absent. Each has a concrete remediation path in `known_limitations.md`.

---

## Next Recommended Phase

**Phase 7 — Production Deployment, CI/CD, Monitoring and SIH Final Presentation.**

Suggested order: (1) build and run the containers on a Docker-enabled host and close T4/T5;
(2) add per-user authentication and ownership checks (F4); (3) Redis-backed rate limiting and
multi-worker deployment (F5/T3); (4) security headers + TLS (F8); (5) Firefox/WebKit regression and
per-route titles; (6) monitoring, drift detection and a model registry; (7) SIH demo narrative built
on this evidence.
