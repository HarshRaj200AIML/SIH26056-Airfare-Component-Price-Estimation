# Final report — Phases 12 to 16

Project: Airfare Component – Price Estimation (active Freebuff worktree
`…/worktrees/25f26004/1994606e75b1bcfd744d51b36209f5f339c8c465e7765f33`).
Model untouched: `phase3-v1.0.0`, Random Forest, MAE ₹2,613.2787 / RMSE ₹4,739.3159 / R² 0.953121 /
MdAPE 11.7669 % / bias +₹297.78. Benchmark Delhi→Mumbai IndiGo Economy 15 days still answers
₹3,390.58 (seen live in the anomaly page's "Model estimate" field).

## A. Phase completion

| Phase | Feature | Backend | Frontend | Database | Tests | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 12 | Route & budget optimizer | services + 2 endpoints + schemas | `/route-optimizer` page | reuses `route_alternatives`, `budget_plans`; migration 0003 indexes | 17 backend + 1 UI | COMPLETE WITH LIMITATIONS |
| 13 | Fare anomaly detection | robust-z service + 3 endpoints | `/anomalies` page | reuses `fare_anomaly_events` | 14 backend + 1 UI | COMPLETE WITH LIMITATIONS |
| 14 | Smart price alerts | alert service, notification providers, 8 endpoints | `/alerts` page | `fare_alerts` columns + `fare_alert_notifications` (0003) | 16 backend + 1 UI | COMPLETE WITH LIMITATIONS |
| 15 | Eco intelligence | emissions service + 3 endpoints | `/eco` page | reuses `eco_estimates` | 14 backend + 1 UI | COMPLETE WITH LIMITATIONS |
| 16 | Integration & QA | router/service wiring, rate limits, CORS PATCH/DELETE | nav + routes + 13-item sidebar | migration upgrade/downgrade verified | 8 integration + full suites | COMPLETE WITH LIMITATIONS |

## B. Files changed

**Created — backend**

* `backend/app/services/reference_data.py`
* `backend/app/services/route_optimizer_service.py`
* `backend/app/services/anomaly_service.py`
* `backend/app/services/alert_service.py`
* `backend/app/services/notification.py`
* `backend/app/services/eco_service.py`
* `backend/app/schemas/route_optimizer.py`, `anomaly.py`, `alerts.py`, `eco.py`
* `backend/app/api/routes/route_optimizer.py`, `anomaly.py`, `alerts.py`, `eco.py`
* `backend/app/database/intelligence_repository.py`
* `backend/alembic/versions/0003_phase12_16_integration.py`
* `backend/tests/test_phase12_route_optimizer.py`, `test_phase13_anomaly.py`,
  `test_phase14_alerts.py`, `test_phase15_eco.py`, `test_phase16_integration.py`

**Modified — backend**

* `backend/app/database/models.py` (alert lifecycle columns; `FareAlertNotification`)
* `backend/app/main.py` (routers, services, rate-limit prefixes, CORS methods, tags, optional poller)
* `backend/app/core/config.py` (reference dataset path, alert/email settings)
* `backend/app/core/exceptions.py` (`UnsupportedRequestError`, 422 `UNSUPPORTED_REQUEST`)
* `backend/tests/test_phase9_schema.py` (expected head revision)
* `backend/tests/test_phase11_fare_calendar.py` (two assertions corrected to ranked order)

**Created — frontend**

* `frontend/src/pages/RouteOptimizerPage.tsx`, `AnomalyPage.tsx`, `AlertsPage.tsx`, `EcoPage.tsx`
* `frontend/src/pages/Phase12Pages.test.tsx`, `frontend/src/tests/fixturesPhase12.ts`

**Modified — frontend**

* `frontend/src/lib/api/types.ts` (Phase 12–15 contracts)
* `frontend/src/lib/api/endpoints.ts` (typed wrappers for every new endpoint)
* `frontend/src/App.tsx` (4 lazy routes), `frontend/src/components/layout/Sidebar.tsx` (4 nav items)
* `frontend/src/tests/server.ts` (MSW handlers), `AppShell.test.tsx` (nav count 9→13 + new links)

**Created — docs / tooling**

* `docs/phase_12_16/PHASE_12_ROUTE_OPTIMIZER.md`, `PHASE_13_ANOMALY_DETECTION.md`,
  `PHASE_14_SMART_ALERTS.md`, `PHASE_15_ECO_INTELLIGENCE.md`, `PHASE_16_INTEGRATION_QA.md`,
  `UPDATED_API_DOCUMENTATION.md`, `DATABASE_MIGRATION_REPORT.md`,
  `SECURITY_REVIEW_PHASE_12_16.md`, `PERFORMANCE_REPORT_PHASE_12_16.md`, this report
* `artifacts/phase12_16_perf.py` (latency harness), `artifacts/dev_ui.db`, `artifacts/api_8011.log`,
  `artifacts/vite_5175.log`

**Deleted:** none.

## C. Database changes

Migration `0003_phase12_16_integration` (revises `0002_create_intelligence_tables`), additive only:

* `fare_alerts` + 11 nullable/defaulted columns (`name`, `alert_type`, `direction`, `stops`,
  `days_left`, `threshold_fare`, `tolerance_pct`, `cooldown_minutes`, `channel`,
  `consecutive_failures`, `last_notified_at`) and index `ix_fare_alerts_alert_type`.
* New `fare_alert_notifications` with FKs (`ON DELETE CASCADE` to alerts, `SET NULL` to events),
  unique `dedup_key`, check constraints on `status`/`channel`, and three indexes
  (unique `notification_id`, `created_at`, `(owner_key, created_at)`).

Verified: upgrade → downgrade 0002 → upgrade again on a scratch SQLite database; the test suite runs the
same migration before every app instance. PostgreSQL: **not verified** (no server available).

## D. API changes

New: `POST /api/v1/routes/optimize`, `GET /api/v1/routes/alternatives`,
`POST /api/v1/anomalies/detect`, `GET /api/v1/anomalies/history`, `GET /api/v1/anomalies/summary`,
`POST|GET /api/v1/alerts`, `GET|PATCH|DELETE /api/v1/alerts/{id}`,
`POST /api/v1/alerts/{id}/evaluate`, `GET /api/v1/alerts/{id}/events`,
`POST /api/v1/alerts/evaluate`, `GET /api/v1/notifications`,
`POST /api/v1/eco/estimate`, `POST /api/v1/eco/compare`, `GET /api/v1/eco/methodology`.

`GET /routes/catalog` was **not** added: `GET /api/v1/routes` already publishes the trained catalogue.
Full request/response reference: `UPDATED_API_DOCUMENTATION.md`.

## E. Frontend changes

Four new lazy-loaded pages plus four sidebar entries (13 links total, matching the required navigation
list). Each page has loading skeletons, an empty state, an inline error alert, validation, and a
permanent limitation panel. Alert actions are keyboard-reachable buttons with `aria-label`s on
destructive actions.

## F. Test results (exact)

* Backend full suite: **244 passed, 10 skipped, 1 failed** in 82.4 s.
  * The failure is `test_model_loading.py::test_model_info_has_no_paths_or_secrets` — pre-existing,
    caused by missing Phase 3 artefacts (`reports/phase3/bias_by_cabin.csv`,
    `reports/phase3/error_by_route.csv`) in this worktree. Not caused by, and not fixed by, Phases 12–16.
  * 10 skips are the PostgreSQL-only tests.
* New backend suites: 17 + 14 + 16 + 14 + 8 = **69 passing**.
* Frontend: **11 files / 64 tests passed**; typecheck clean; production build succeeded (~0.63 s).
* Browser (real API on :8011, SPA on :5175): route optimizer returned 30 candidates with a stored plan;
  anomaly detection returned `normal · high`, score 1.455, n = 9,982, stored; alert create + evaluate
  produced a real in-app notification ("sent", ₹5,999.61 ≤ ₹7,000) while the ₹4,000 alert correctly
  returned `not triggered`; eco page returned 304.85 kg CO2e and a 4-route ranked comparison after a
  bug fix found in this check (see below).
* Security: `/backend/tests/test_security.py` 11 tests passing; new owner-scoping test passing.
* PostgreSQL: not available — the 10 skipped tests are recorded as a gap, not as passes.

**Defect found and fixed during browser verification:** the eco page built its comparison batch from
"every city except the destination", which could include the origin, so `/eco/compare` rejected the batch
(422) and the page discarded a valid estimate. Fixed in `EcoPage.tsx` (exclude origin and destination;
treat the comparison as a non-fatal secondary request), re-verified live and with typecheck/tests/build.

## G. Performance (measured, this machine, in-process)

| Endpoint | p50 | p95 |
| --- | ---: | ---: |
| `POST /routes/optimize` (30 candidates) | 1668.8 ms | 5137.1 ms |
| `POST /routes/optimize` (5 candidates) | 921.5 ms | 1089.7 ms |
| `GET /routes/alternatives` | 5332.9 ms | 5822.4 ms |
| `POST /anomalies/detect` | 142.3 ms | 174.7 ms |
| `POST /alerts/{id}/evaluate` | 396.2 ms | 590.1 ms |
| `POST /eco/estimate` | 10.1 ms | 14.4 ms |
| `GET /eco/methodology` | 6.1 ms | 7.5 ms |

Frontend production chunks: anomaly 10.99 kB, alerts 11.56 kB, eco 9.23 kB (route-split); shell 379 kB
(123.8 kB gzip). No caching added; no memory profiler run. Details in `PERFORMANCE_REPORT_PHASE_12_16.md`.

## H. Scientific limitations and inactive features

1. Predictions and every new estimate are historical-pattern model outputs, not live fares.
2. No departure date in the corpus (`date_effects_available: false`): no seasonality/weekday effects.
3. Fare Calendar still reports `axis = days_left`.
4. Anomaly detection is statistical, never fraud or manipulation; no probabilities are emitted; thin
   groups return `insufficient_evidence` and are not stored.
5. Connecting candidates are sums of two independent estimates, `bookable: false`, no schedule or layover
   (`duration_excludes_layover: true`).
6. Alerts evaluate **model estimates**; `observed_fare_below` is `provider_inactive` because no verified
   observation feed exists. Email provider `available: false` (no SMTP). The poller is off by default.
7. Alert ownership is an API-key hash or a single tenant — not user accounts.
8. Emission factors are DEFRA/DESNZ 2024 short-haul (CO2 0.15101, CO2e 0.24587 kg/pkm), great-circle
   ×1.08, Business ×2.9, +7 % per stop (project assumption). `data_quality: approximate`; not measured,
   not compliance-grade.
9. Prediction intervals remain empirical uncertainty bands, not fare guarantees.
10. Hyderabad–Bangalore Business remains a disclosed weak segment.
11. `route_alternatives`/`budget_plans` rows persist even though no itinerary is bookable; the API marks
    them as estimates.

## I. Existing feature regression

* `POST /predict` benchmark still ₹3,390.58 with interval ₹1,519.43–₹5,261.73 (asserted by the existing
  prediction tests; the value is also visible live on the anomaly page).
* Phase 9 explanation, Phase 10 advice, Phase 11 fare calendar, Phase 4 history and model-info,
  `/health` and `/ready` endpoints all pass in the 244-test run and answer live on :8011
  (`health=200`, `ready=200`).
* Frontend regression: Dashboard, Predict, Results, Explain, Advice, Fare Calendar, History, Model and
  Status pages keep their tests (11 files, all green) and their routes.
* No model file, model version, metric or historical QA artefact was modified.

## J. Final assessment

| Phase | Status | Why |
| --- | --- | --- |
| 12 | **COMPLETE WITH LIMITATIONS** | fully implemented, tested, live-verified; latency high on 30-candidate requests; estimates only |
| 13 | **COMPLETE WITH LIMITATIONS** | corpus-reference anomalies only; no date dimension; explicitly not fraud detection |
| 14 | **COMPLETE WITH LIMITATIONS** | in-app delivery verified end to end; email and live-observation providers intentionally inactive; key-hash tenancy, not accounts |
| 15 | **COMPLETE WITH LIMITATIONS** | documented factors and versioning; approximate route-level method, no aircraft data |
| 16 | **COMPLETE WITH LIMITATIONS** | integrated, regressions green, migration verified on SQLite; PostgreSQL unverified and one pre-existing unrelated test failure remains |

No phase is BLOCKED. No phase is fully COMPLETE in the strict sense, because each carries at least one
honest environmental or scientific limitation listed in section H.

---

## Addendum — correction and re-verification pass, 2026-11-24

This addendum records a maintenance pass after the report above. No feature was re-implemented, no model,
migration, database row or historical audit report was modified, and nothing was deleted.

### 1. Documentation corrections

`fare_anomalies` → **`fare_anomaly_events`** in three places (the ORM table and the SQLite schema both use
`fare_anomaly_events`; the documents were wrong, not the code): `PHASE_13_ANOMALY_DETECTION.md` §5,
`DATABASE_MIGRATION_REPORT.md` §3, and the Phase 13 row of section A above. No remaining occurrence of the
wrong name exists in `docs/`, `backend/` or `frontend/src/`.

### 2. Phase 11 documentation added

The Fare Calendar shipped without a documentation folder. Added retrospectively, describing the existing
code without changing it:

* `docs/phase_11/README.md`
* `docs/phase_11/PHASE_11_FARE_CALENDAR.md` — method, contract fields, `axis`/`date_effects_available`,
  ranking and `meaningful_difference` rule, UI behaviour, the 18 existing tests and the limitations.

### 3. Development startup resolved

A repository-root `.env` (gitignored, no secrets) now sets `ENVIRONMENT=development`,
`DATABASE_URL=sqlite:///./artifacts/dev_ui.db`, `PERSISTENCE_ENABLED=true`. Validated end to end by
starting a second instance on `:8012` with only `.env` in effect: `/health` returned 200 with
`environment: development` and the model ready, then the test instance was stopped (the original
`:8011` server and the `:5175` dev server were left running). Previously the API only ran
when `DATABASE_URL` was exported by hand, because the default settings target PostgreSQL. No `.env` was
overwritten (none existed) and `backend/.env` was not created. Note for maintainers: the tracked
`.env.example` documents the Phase 8 deployment contract (`AUTH_*`, `APP_ENV`, port 8000) and is **not**
the configuration this Settings class reads — it was left untouched as historical deployment evidence.

### 4. Test infrastructure fix (not a test weakening)

The full frontend suite intermittently failed 3 tests (`AdvicePage` ×2, `FareCalendarPage` ×1) while the
same files passed alone and the suite passed with `--no-file-parallelism`. Cause: Vitest's 5 s per-test
budget against CPU contention (those tests take 1.3–2.2 s each; 11 jsdom files in parallel on a loaded
machine crossed 5 s). Fix: `testTimeout`/`hookTimeout` = 20 s in `frontend/vite.config.ts`. No assertion,
test or production behaviour changed; the parallel suite is green again.

### 5. Re-verification results (2026-11-24)

| Check | Result |
| --- | --- |
| Backend full suite | **244 passed, 10 skipped, 1 failed** (85.9 s) — identical to the pre-pass baseline; the failure is the pre-existing Phase 3 artefact test |
| New Phase 12–16 suites | 69 passing (unchanged) |
| Frontend tests | **11 files / 64 tests passed** (22.4 s, parallel) after the timeout fix |
| Typecheck | `tsc -b --noEmit` clean |
| Production build | `vite build` succeeded (779 ms) |
| API endpoints | 28 paths served; health 200, ready 200, model `phase3-v1.0.0` ready, DB dialect sqlite |
| Route optimizer page | Delhi→Mumbai + IndiGo preference → 5 candidates, best ₹6,585 (interval ₹4,714–₹8,456), plan stored, `insufficient_evidence` without a budget, bookability warnings rendered |
| Anomaly page | ₹9,500 scored `normal · high`, score 1.455, n = 9,982, stored; history table renders previous detections; "Not fraud detection" panel present |
| Alerts page | 2 stored alerts listed as `active`; provider panel shows in-app available, email inactive, live observations unavailable; one in-app notification delivered earlier is listed as `sent` |
| Eco page | Business Delhi→Mumbai → **884.08 kg CO2e** per passenger (304.85 × 2.9 cabin multiplier), 542.99 kg CO2, 1,239.9 km, 713.0 g/pkm; 4-route comparison; methodology + assumptions rendered |
| Browser console | no application errors (only Vite HMR/dev-server messages) |

Benchmark unchanged and still visible in the UI: model estimate **₹3,390.58** for Delhi→Mumbai IndiGo
Economy at 15 days.

### 6. Performance re-measured

Recorded in `PERFORMANCE_REPORT_PHASE_12_16.md` §6. The two runs of the same harness differ where CPU
contention bites: `POST /routes/optimize` (30 candidates) measured 1.67 s p50 / 5.14 s p95 when quiet and
4.32 s p50 / 4.73 s p95 while the dev server, browser and test runs shared the machine. Every metadata and
arithmetic endpoint stayed in the 6–28 ms band across both runs. The honest statement is
"≈1.7–4.3 s for a 30-candidate optimization on this machine, load-dependent"; no caching was added.

### 7. Unresolved issues (unchanged or newly documented)

1. **`test_model_info_has_no_paths_or_secrets` still fails** — the two Phase 3 CSVs are absent.
   **Option D was approved on 2026-11-24:** the gap is accepted as a documented limitation, no CSV was
   fabricated or reconstructed, and the test was not edited, skipped or weakened. Closure steps are in
   `PHASE3_ARTIFACT_GAP.md` §6 should the artefacts ever be supplied.
2. **PostgreSQL unverified** (no server; 10 tests skip).
3. **Live fare observations unavailable** (`provider_inactive`), **email inactive** (`available: false`).
4. **No automated browser/e2e run** — `qa/` declares Playwright but no browsers/specs were executed here;
   verification was a manual Chromium pass recorded above.
5. **`.env.example` is stale** relative to the current Settings class (Phase 8 contract); flagged, not edited.
6. **Optimizer latency** stays the main performance follow-up (dedupe identical feature vectors or price
   lazily).

### 8. Status after the pass

Phases 12–16 are confirmed as **COMPLETE WITH LIMITATIONS**, and no phase is BLOCKED. This pass corrected
documentation, restored the missing Phase 11 documentation, removed a hand-exported startup dependency,
stabilised the frontend suite and re-proved the behaviour end to end. It did not close the Phase 3 artefact
gap (now formally accepted under Option D), the PostgreSQL gap or the provider-dependent features.

**Backend test success is not claimed.** The exact result stands at 244 passed, 10 skipped,
**1 failed**, and has been reported that way everywhere in this document set.

Handover summary and remaining-limitation closure steps: `docs/phase_12_16/HANDOVER.md`.
