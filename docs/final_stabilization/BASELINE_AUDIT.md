# Baseline audit — final stabilization cycle

Read-only audit performed **before** any change in this cycle. Date: 2026-11-24.

## 1. Workspace root

```
C:/Users/harsh/.freebuff/worktrees/25f26004/1994606e75b1bcfd744d51b36209f5f339c8c465e7765f33
```

No other worktree, project copy or Git operation was used at any point.

## 2. Repository shape

| Area | Evidence |
| --- | --- |
| Backend | `backend/app/{api/routes, core, database, schemas, services, utils}`, `backend/alembic/versions/{0001,0002,0003}`, `backend/tests` (21 test modules) |
| Frontend | `frontend/src/{pages, components/{ui,layout,predict,results,explain}, hooks, context, lib/api, tests}`, Vite 8 + React + TS + Tailwind |
| ML | `models/phase3/` (7.9 MB incl. `best_model.joblib`, `conformal.json`, `feature_schema.json`, metadata, metrics, 11 candidate JSONs) |
| Data/reports | `data/{raw,phase3/tuning,manifests}`, `reports/{phase3,phase4,data_quality,figures}`, `docs/` (phase3…phase_12_16) |
| QA | `qa/` (contract script, locust load script, start scripts, `package.json` declaring Playwright 1.65.1 + axe) |
| Env | `.env` (created in the previous pass, gitignored, SQLite dev), `.env.example` (historical Phase 8 template), no `.env.local`, no `backend/.env` |
| Backups | `artifacts/backups/2026-11-24/`, `artifacts/backups/2026-11-24-option-d/` |

Runtime versions: Python **3.14.7** (project venv), Node **v26.13.1**, npm **11.20.0**.
Backend libraries: fastapi 0.165.0, uvicorn 0.54.0, SQLAlchemy 2.0.58, Alembic 1.20.1, pydantic 2.14.3
(+ pydantic_core 2.50.4 vendored locally), pandas 2.3.3, scikit-learn 1.9.1, shap 0.54.1,
psycopg2-binary 2.9.13, pytest 9.2.0.

## 3. Model artefact

| Item | Value |
| --- | --- |
| Path | `models/phase3/best_model.joblib` |
| Size | 8,153,468 bytes |
| SHA-256 | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` |
| Version | `phase3-v1.0.0`, Random Forest, split-conformal intervals |
| Matches handover baseline | **yes** |

## 4. Database

* Development: **SQLite** at `artifacts/dev_ui.db` (212,992 bytes at audit), `alembic_version =
  0003_phase12_16_integration`.
* Default `Settings.database_url` still points at PostgreSQL
  (`postgresql+psycopg2://airfare:airfare@localhost:5432/airfare`) — overridden by the root `.env`.
* Migration chain verified by reading `revision`/`down_revision`:
  `0001_create_prediction_history → 0002_create_intelligence_tables → 0003_phase12_16_integration`.
* Tables: `prediction_history`, `fare_scenarios`, `fare_recommendations`, `fare_alerts`,
  `fare_alert_events`, `fare_alert_notifications`, `route_alternatives`, `budget_plans`,
  `fare_anomaly_events`, `eco_estimates`.
* **PostgreSQL: not installed and not running** (no `psql`/`pg_ctl`/`postgres`/`pg_isready` on PATH,
  nothing on 5432, no Docker, no WSL service) → 10 PostgreSQL tests skip.

## 5. API and frontend routes

* 28 OpenAPI paths (25 under `/api/v1`): health/ready, predict, predict/explain, advice, fare-calendar,
  airlines, routes, cabins, stops, model-info, predictions, predictions/{id}, routes/optimize,
  routes/alternatives, anomalies/{detect,history,summary}, alerts CRUD + evaluate + events,
  notifications, eco/{estimate,compare,methodology}.
* Frontend routes: `/`, `/predict`, `/results`, `/advice`, `/fare-calendar`, `/explain`, `/history`,
  `/history/:id`, `/model`, `/route-optimizer`, `/anomalies`, `/alerts`, `/eco`, `/status`, `/dashboard`
  redirect, 404. Sidebar: 13 links.

## 6. Test and build baseline (last verified state at audit)

| Check | Result |
| --- | --- |
| Backend `pytest backend/tests -q` | 244 passed, 10 skipped, **1 failed** (85.9 s) |
| Phase 12–16 suites | 69 passed |
| Frontend `npm run test:run` | 11 files, 64 passed |
| `npm run typecheck` | clean |
| `npm run build` | passed |
| Automated browser E2E | **none existed** (no specs, no installed browsers) |

Known failure: `backend/tests/test_model_loading.py::test_model_info_has_no_paths_or_secrets` — needs
`reports/phase3/bias_by_cabin.csv` and `error_by_route.csv`, both absent. Accepted under **Option D**
(2026-11-24); no test was edited, skipped or weakened.

## 7. Services at audit

| Service | Address | PID |
| --- | --- | --- |
| API (uvicorn, SQLite dev DB) | 127.0.0.1:8011 | 11928 |
| SPA (Vite dev, proxy → 8011) | 0.0.0.0:5175 | 12916 |
| PostgreSQL | — | not running |
| Redis | — | not installed/running |

`GET /health` and `GET /ready` both 200; model ready; DB dialect sqlite.

## 8. Existing limitations carried into this cycle

1. Phase 3 CSVs missing (Option D accepted) → one failing test, empty `known_weaknesses`.
2. PostgreSQL integration unverified (10 skips).
3. No live fare-observation provider → `provider_inactive`; alerts use model estimates only.
4. Email notifications disabled (no SMTP credentials).
5. Rate-limit store in-process; alert ownership is key-hash/single-tenant, not accounts.
6. Optimizer latency 1.7–4.3 s p50 for 30 candidates depending on load.
7. `.env.example` stale relative to the current `Settings` class.
8. No browser E2E suite installed or run (closed in this cycle — see `E2E_TEST_REPORT.md`).
9. Scientific limits: no departure date (days_left axis only), approximations for emissions, anomaly ≠
   fraud, empirical (not guaranteed) intervals.

## 9. Files that this cycle expected to touch

| Planned change | File | Why |
| --- | --- | --- |
| Automated E2E suite | new `qa/playwright.config.ts`, `qa/e2e/*.ts` | Phase D requirement; no specs existed |
| Dev env template | new `.env.local.example` | stale `.env.example` must stay as historical evidence |
| Documentation | new `docs/final_stabilization/*.md` | Phases A–K deliverables |
| Route optimizer | **no change planned** unless profiling proved a safe win (see `OPTIMIZATION_REPORT.md`) | correctness first |

No deletion, no model change, no migration, no database reset was planned or performed.
