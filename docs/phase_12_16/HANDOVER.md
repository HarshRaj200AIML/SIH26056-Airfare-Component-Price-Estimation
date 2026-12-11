# Handover — Airfare Price Estimation, Phases 12–16

Date: 2026-11-24. Status: **COMPLETE WITH LIMITATIONS** (no phase blocked, no phase claimed fully complete).
Backend test success is **not** claimed — see §2.

## 1. What is delivered and working

| Area | State |
| --- | --- |
| Phase 12 route/budget optimizer | 2 endpoints, deterministic disclosed ranking, persistence; tested (17) + UI |
| Phase 13 anomaly detection | robust modified z-score over corpus reference groups; 3 endpoints; `insufficient_evidence` never stored; 14 tests + UI |
| Phase 14 smart alerts | CRUD, pause/resume, evaluate, cooldown + dedup, expiry, in-app delivery, provider status; 16 tests + UI |
| Phase 15 eco intelligence | documented DEFRA/DESNZ 2024 factors, versioned `eco-2024-v1`, comparison + methodology; 14 tests + UI |
| Phase 16 integration | routers, services, rate limits, CORS PATCH/DELETE, migration 0003, nav; 8 tests |
| Phase 11 documentation gap | closed retrospectively (`docs/phase_11/`) |
| Existing Phases 1–11 | unchanged; benchmark ₹3,390.58 still served |

Run it:

```bash
# repository root
PYTHONPATH=. .venv/Scripts/python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8011
# frontend/
npx vite --port 5175        # proxies /api, /health, /ready, /openapi.json to :8011
```

`.env` at the repository root supplies the secret-free SQLite dev configuration
(`DATABASE_URL=sqlite:///./artifacts/dev_ui.db`); it is gitignored and must not be reused for a shared or
public deployment.

## 2. Exact test state (last run 2026-11-24)

| Suite | Result |
| --- | --- |
| Backend `pytest backend/tests -q` | **244 passed, 10 skipped, 1 failed** (85.9 s) |
| Phase 12–16 suites | 69 passed (17 + 14 + 16 + 14 + 8) |
| Frontend `npm run test:run` | 11 files, **64 passed** (22.4 s) |
| Frontend `npm run typecheck` | clean |
| Frontend `npm run build` | success (779 ms) |

The single backend failure is `backend/tests/test_model_loading.py::test_model_info_has_no_paths_or_secrets`
(pre-existing; missing Phase 3 CSVs). It is reported, never skipped or edited.

## 3. Remaining limitations and the exact steps to resolve them

| # | Limitation | Impact | Exact resolution steps |
| --- | --- | --- | --- |
| 1 | **Phase 3 CSVs absent** — `reports/phase3/bias_by_cabin.csv`, `error_by_route.csv` (Option D accepted 2026-11-24) | one backend test fails; `known_weaknesses` in `/model-info` is empty in this worktree, so cabin-bias and worst-route disclosures are narrative-only | Copy the original CSVs from the environment that produced `reports/phase3/diagnostics.json` into `reports/phase3/` (columns `group,bias,n` and `group,mae,bias,n`), then re-run `pytest backend/tests/test_model_loading.py -q`. Alternative: regenerate with `src/evaluation/analyze.py` into a scratch directory after restoring the audited feature table + `model_comparison.csv`, validate against `diagnostics.json`, then copy only the two CSVs. **Never** fabricate them, never edit the test, never overwrite `reports/phase3/` with a regeneration run. |
| 2 | **PostgreSQL unverified** | 10 `test_postgres_integration.py` tests skip; production dialect not proven | Provision PostgreSQL 16, set `DATABASE_URL=postgresql+psycopg2://…`, run `alembic upgrade head`, `pytest backend/tests/test_postgres_integration.py -q`, then the full suite. Expect the skip count to drop to 0. |
| 3 | **No live fare observations** | `observed_fare_below` alerts return `provider_inactive`; alerts only react to model estimates | Integrate a verified fare provider behind an observation-ingestion interface (provider licence + API credentials required), store observations separately from predictions, then enable that alert type. Do not relabel model estimates as observations. |
| 4 | **Email notifications inactive** | `EmailProvider.available = false`; deliveries recorded `skipped` with a reason | Supply SMTP credentials and set `ALERT_EMAIL_ENABLED=true` with `ALERT_EMAIL_*` values; send one test notification and verify `status = sent` before enabling for users. |
| 5 | **No automated browser/e2e run** | UI verified manually in Chromium only | `qa/package.json` already declares Playwright; install browsers (`npx playwright install`), add specs for the four new pages against `:5175`/`:8011`, run `npm run e2e` in `qa/`. |
| 6 | **Optimizer latency** | 30-candidate requests ≈1.7–4.3 s p50 depending on CPU load (p95 to 5.1 s when quiet) | Dedupe model calls for identical feature vectors and/or price alternatives lazily; only then consider a model-version-keyed short-TTL memo. Re-measure with `artifacts/phase12_16_perf.py`. |
| 7 | **Rate-limit store is in-process** (pre-existing) | effective limit multiplies by worker count | Move to a shared store (Redis) as Phase 5 backlog describes; not required for correctness today. |
| 8 | **Alert identity is key-hash/single tenant** | no per-user accounts | Add real auth before multi-tenant use; until then document ownership as tenant scope, not identity. |
| 9 | **`.env.example` stale** | describes the Phase 8 `AUTH_*`/port-8000 contract, not current `Settings` | Regenerate from `backend/app/core/config.py` fields when the deployment story is revisited; it was intentionally left untouched as historical evidence. |
| 10 | **Scientific limits** | see `FINAL_PHASE_12_16_REPORT.md` §H | Not resolvable by engineering: corpus has no departure date/booking timestamp (`date_effects_available: false`), estimates are historical-pattern outputs, emissions are approximations, anomalies are statistical not fraudulent. |

## 4. Where the evidence lives

* `docs/phase_12_16/` — phase reports, API documentation, migration report, security review, performance
  report, final report (+ addendum), Phase 3 artefact investigation.
* `docs/phase_11/` — retrospective Fare Calendar documentation.
* `artifacts/phase12_16_perf.py` — latency harness (creates a scratch DB outside the project).
* `artifacts/backups/2026-11-24/`, `artifacts/backups/2026-11-24-option-d/` — pre-edit copies.
* `artifacts/dev_ui.db`, `artifacts/api_8011.log`, `artifacts/vite_5175.log` — dev database and logs.

## 5. Do not

* Do not retrain, replace or re-hash the Phase 3 model (baseline
  `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4`).
* Do not fabricate Phase 3 artefacts or weaker tests to make the suite green.
* Do not reset or delete the development databases or historical QA reports.
* Do not commit `.env` files or place any secret in the repository.
