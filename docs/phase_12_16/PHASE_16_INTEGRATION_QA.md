# Phase 16 — Integration and QA

Status: **COMPLETE WITH LIMITATIONS** (one pre-existing, unrelated backend failure remains; PostgreSQL
paths are unverified on this machine)

## 1. What "integration" means here

Phases 12–15 are wired into the same application, database, middleware and frontend shell as Phases
1–11 — no parallel service, no separate port, no mocked data path:

* `backend/app/main.py` registers the four new routers under `/api/v1` and instantiates the four services
  with the existing `ModelService` and database hand-off; the OpenAPI schema gains the `routes`,
  `anomalies`, `alerts` and `eco` tags.
* The shared rate limiter covers `/routes/optimize`, `/anomalies/detect`, `/eco/estimate` and
  `/eco/compare`.
* CORS allows `PATCH` and `DELETE`, so the alert lifecycle is callable from the SPA.
* One migration (`0003_phase12_16_integration`) carries every schema change needed by Phases 12–15.
* The SPA adds four routes (`/route-optimizer`, `/anomalies`, `/alerts`, `/eco`) and four sidebar
  entries; the existing catalogue hook, cards, fields, alerts and formatting helpers are reused.

## 2. End-to-end flow verified on this machine

A single live `TestClient` session against a migrated SQLite database exercised the flows end to end:

1. `POST /routes/optimize` → 200, candidates ranked and persisted (`route_alternatives`, `budget_plans`).
2. `POST /anomalies/detect` → 200, `scored` for a corpus-backed group; a thin group returned
   `insufficient_evidence` and wrote nothing.
3. `POST /eco/estimate` → 200, `1239.9 km`, `304.85 kg CO2e`; `GET /eco/methodology` returned the same
   factors.
4. Alerts:
   `POST /alerts` → 201 → `POST /alerts/{id}/evaluate` → condition met → notification `sent`
   → second evaluation inside the cooldown → `duplicate_suppressed` → `PATCH` pause → evaluate →
   `paused` → `PATCH` resume → evaluate → delivered → `DELETE` → 204 and the notification rows are gone.
5. `GET /predictions` (Phase 4), `POST /advice` (Phase 10) and `GET /predictions/{id}/explanation`
   (Phase 9) still answer with their pre-existing shapes — the regression suite below covers them.

## 3. Test evidence

### New backend suites (69 tests, all passing)

| File | Tests |
| --- | --- |
| `backend/tests/test_phase12_route_optimizer.py` | 17 |
| `backend/tests/test_phase13_anomaly.py` | 14 |
| `backend/tests/test_phase14_alerts.py` | 16 |
| `backend/tests/test_phase15_eco.py` | 14 |
| `backend/tests/test_phase16_integration.py` | 8 |

They cover: ranking determinism and component disclosure, unsupported pairs, budget/no-budget
feasibility, persistence and its absence, connecting-candidate honesty, anomaly thresholds and the
IQR/MAD fallback, insufficient evidence not persisted, alert CRUD, ownership isolation, cooldown and
dedup, expiry, provider-inactive behaviour, eco formula/factors/cabin/stop effects, unknown-city
rejection, and cross-phase regressions.

### Full backend suite

```
244 passed, 10 skipped, 1 failed in 82.4 s
```

* 10 skipped: PostgreSQL-only tests (no server on this machine).
* 1 failed: `test_model_loading.py::test_model_info_has_no_paths_or_secrets` — pre-existing and
  unrelated to Phases 12–16. It needs the Phase 3 diagnostic artefacts
  (`reports/phase3/bias_by_cabin.csv`, `reports/phase3/error_by_route.csv`), which are absent from this
  worktree. It was failing before this work started and was **not** fixed by editing the test.

### Existing assertions adjusted (never weakened)

* `test_phase9_schema.py` — the expected Alembic head is now `0003_phase12_16_integration`.
* `test_phase11_fare_calendar.py` — two assertions expected insertion order; the endpoint sorts by rank
  and the assertions now check the ranked order (the earlier text was already wrong; the behaviour is
  unchanged).
* `frontend/src/components/layout/AppShell.test.tsx` — the nav link count is now 13 instead of 9, with
  assertions for the four new destinations. This is a required update, not a relaxed check.

## 4. Frontend checks

```
npm run typecheck   → clean (tsc -b --noEmit)
npm run test:run    → 11 files, 64 tests passed
npm run build       → built in 0.63 s
```

The four new pages have rendering/interaction tests in `frontend/src/pages/Phase12Pages.test.tsx`
(4 tests) driven by MSW fixtures recorded from the real response shapes. `AdvicePage.test.tsx` is slow
(~2 s per test) and can exceed the default timeout when the whole suite runs on a loaded machine; it
passes alone and in the final full run.

## 5. Migration QA

`alembic upgrade head`, `downgrade 0002` and `upgrade head` again were executed on a scratch SQLite
database without error; see `DATABASE_MIGRATION_REPORT.md`.

## 6. Honest gaps

1. PostgreSQL was **not** available: the new migration and queries are dialect-neutral and the 10 skipped
   tests document the gap.
2. The browser UI was exercised through the real API on the local dev server, but no automated
   end-to-end (Playwright) suite was added — the project has no e2e harness.
3. No live fare feed exists, so no observed-price path could be tested end to end; the
   `provider_inactive` behaviour is what is verified.
4. The optimizer is slow on large candidate sets (see the performance report).
5. The Phase 3 diagnostic artefacts are missing in this worktree; one pre-existing test needs them
   (`PHASE3_ARTIFACT_GAP.md` records the full investigation and the approval options).
6. No automated browser (Playwright/e2e) suite exists: `qa/package.json` declares `playwright test` and
   `@playwright/test ^1.65.1`, but no e2e spec was run here and browser binaries were never verified.
   The four new pages were checked manually in a real Chromium tab against the live API.
7. PostgreSQL, a live fare-observation provider and email delivery remain unverified/inactive; see
   §7 below.

## 7. Honest limitation register (updated 2026-11-24)

| Capability | State | Evidence |
| --- | --- | --- |
| PostgreSQL persistence | **unverified** | no server on this machine (nothing listening on 5432); 10 tests in `test_postgres_integration.py` skip via `skipif`; the migration is dialect-neutral by construction only |
| Live fare observations | **unavailable, by design** | no provider configured; `observed_fare_below` alerts answer `provider_inactive`; `provider_status.live_observation_source.available = false` in every `/notifications` response |
| Email notifications | **inactive** | `EmailProvider.available = false`, `ALERT_EMAIL_ENABLED` unset, deliveries recorded `skipped` with a reason (verified in the inbox UI) |
| Browser automation | **not run** | Playwright dependency declared in `qa/`, no installed browsers, no spec executed; manual Chromium checks only |
| Rate-limit store | in-process per worker | pre-existing Phase 4 limitation, unchanged |
| Alert identity | API-key hash or single tenant | not user accounts; documented in API docs and UI copy |

## 8. Local development startup (resolved 2026-11-24)

Before this pass the API only started when the shell exported `DATABASE_URL` by hand, because the default
settings point at PostgreSQL. A repository-root `.env` now supplies a secret-free SQLite configuration:

```
ENVIRONMENT=development
DATABASE_URL=sqlite:///./artifacts/dev_ui.db
PERSISTENCE_ENABLED=true
```

* `.env` is already ignored by `.gitignore` (line 2) and contains **no secrets and no production values**.
* Start from the repository root so the relative database path resolves:
  `PYTHONPATH=. .venv/Scripts/python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8011`.
* The SPA proxies `/api`, `/health`, `/ready` and `/openapi.json` to `127.0.0.1:8011`, so it runs
  same-origin on port 5175 with `npx vite --port 5175`.
* No API key is configured, so alert endpoints run in prototype mode scoped to the single local tenant.
  Do not reuse this file for a shared or public deployment.
* `backend/.env` is also read by `Settings`; it does not exist and was not created.

## 9. Test-suite stability fix (2026-11-24)

A full `npm run test:run` failed three tests (`AdvicePage` ×2, `FareCalendarPage` ×1) while the same
files passed on their own and the whole suite passed with `--no-file-parallelism`. Cause: Vitest's 5 s
per-test wall-clock budget versus CPU contention — those tests legitimately take 1.3–2.2 s each, and 11
jsdom files running in parallel on a loaded machine exceeded the budget. Fix: `testTimeout` and
`hookTimeout` raised to 20 s in `frontend/vite.config.ts`. No assertion, test or production behaviour was
changed. After the fix the parallel full suite is 11 files / 64 tests passing in 22.4 s.
