# Phase 6 — Repository & Architecture Audit

Date: 2026-11-15. Scope: the Phase 1–5 tree as it exists in this repository, audited before any Phase 6
change. Everything below was read from source, executed, or measured — no item is inferred from
documentation alone.

---

## 1. What actually exists

| Layer | Location | Reality check |
|---|---|---|
| Research/architecture docs | `docs/00`–`docs/phase_5` | Present, consistent with code |
| Data engineering | `src/acquisition`, `src/cleaning`, `src/features`, `config/` | 300,153-row audited feature table; Phase 2 artifacts on disk |
| ML | `src/models`, `models/` | Random Forest `phase3-v1.0.0` (joblib), SHAP explainer, conformal calibrators |
| API | `backend/app` (43 modules) | FastAPI 0.11x, SQLAlchemy 2.x, Alembic, Pydantic v2 |
| Database | `backend/alembic/versions/0001_create_prediction_history.py` | One table, `prediction_history` |
| Frontend | `frontend/` (React 19 + TS + Vite 7 + Tailwind v4) | 7 routes, real API client, no mocked data |
| Containers | `backend/Dockerfile`, `backend/docker-compose.yml`, `.dockerignore` | **No frontend Dockerfile; no root compose file** |
| Tests | `tests/` (69), `backend/tests/` (102) | Phase 2/3 gates + API/unit/service tests |
| CI | — | **Absent before Phase 6** |

## 2. Request path (verified by execution)

```
React route → lib/api/client.ts (axios, 20 s timeout, X-API-Key from localStorage)
  → lib/api/endpoints.ts → Vite proxy /api → uvicorn :8000
  → middleware (request id, size limit, rate limit, CORS, API key)
  → routers/v1 → services/prediction_service (schema validation + model allowlist)
  → ml/model_loader (single load at startup) → sklearn pipeline.predict
  → interval service (split conformal, Mondrian by cabin)
  → repository → SQLAlchemy session → PostgreSQL/SQLite prediction_history
  → response envelope {success, request_id, prediction, model, warnings}
```

`/api/v1/predict/explain` reuses the same validation path, then `shap.TreeExplainer` contributions,
then checks additivity (`baseline + Σ contributions == estimate`).

## 3. Component dependencies and coupling

- **Model artifacts are a hard runtime dependency.** `MODEL_DIR` is read at startup; a missing dir
  yields a service that starts but reports `model: unavailable` and returns 503 `MODEL_UNAVAILABLE`
  on predictions (verified on :8014). No fallback model exists by design.
- **Persistence is optional at runtime.** `PERSISTENCE_ENABLED=false` or an unreachable database
  degrades to `persisted: false` + `PERSISTENCE_UNAVAILABLE` warning while still serving fares
  (verified on :8013). This is a genuine strength: prediction does not depend on the database.
- **Frontend and backend share a contract but not a schema package.** Types are hand-written in
  `frontend/src/lib/api/types.ts`. There is no generated client, so drift is possible and is only
  caught by tests (this audit found one such drift — see D2).
- **Rate limiting and API keys are in-process**, so they are per-worker and reset on restart. Fine for
  a single-instance staging deployment, not for horizontal scaling.
- **Alembic is the only schema authority.** `backend/app/db/init_db.py` does not create tables in
  production paths; a missing migration is a startup-visible failure, not a silent `create_all`.

## 4. Defects found in this audit

| # | Severity | Defect | Evidence | Status |
|---|---|---|---|---|
| D1 | **Critical** | `alembic upgrade head` reported success but created nothing on PostgreSQL. `SELECT pg_advisory_lock(...)` opened an implicit SQLAlchemy 2.x transaction; Alembic's own `COMMIT` therefore never committed the DDL. SQLite hid this because its DDL auto-commits. | Empty database after a green upgrade: no `prediction_history`, no `alembic_version`; exit code 0 | **Fixed** in `backend/alembic/env.py` (explicit `connection.commit()` after lock acquisition and after unlock). Verified: table + version row now persist; downgrade→upgrade round trip passes |
| D2 | High | Error envelope inconsistency: model/category errors return `details.field` (string) while schema errors return `details.fields[]` (array). The form read only one shape, so schema-level errors were attached to no input and only surfaced as a generic banner. | Contract suite cases `unknown origin rejected` vs `missing field` | **Fixed** in `PredictionForm` (`extractFieldIssues()` normalises both) + regression test |
| D3 | High | A 200 response that did not match the contract (`{"prediction": null}`) crashed the results route: React unmounted the tree and the user saw a **blank white page**. No runtime guard, no error boundary. | Browser journey 4: `bodyStartsWith: ""`, `url: /results` | **Fixed**: runtime guards in `endpoints.ts` (`INVALID_RESPONSE`), `ErrorBoundary` around the router, `ResultsPage` guards rehydrated state; verified in browser and by 2 new tests |
| D4 | Medium | `/ready` returns 503 when a dependency is down, and the client treated that as an error, so the status page showed `—` instead of the actual readiness detail. | DB-down journey | **Fixed**: `api.readiness` accepts 200/503 as data; page now shows *not ready* plus per-check rows |
| D5 | Medium | Text token `ink-400` (#8494a8) failed WCAG 1.4.3 on every page (3.1:1 on white, 2.9:1 on canvas). | axe-core: 109 nodes across 7 pages | **Fixed**: token darkened to #5f6d84 (5.24:1 / 4.91:1 / 4.81:1); axe re-run → 0 violations |
| D6 | Medium | History detail drawer ignored `Escape`; only a mouse click closed it, and focus did not move into the panel. | Manual keyboard pass | **Fixed**: keydown handler + focus on open, drawer closes with Escape (browser + unit test) |
| D7 | Low | `/history` recap text and `#id` cells rely on `ink-400`; fix D5 covers them, but the same token is used for placeholders, so placeholders are now darker than the design system originally specified. | Visual check | Accepted (contrast wins over aesthetics) |

## 5. Integration risks (open)

1. **No frontend container image.** `backend/docker-compose.yml` orchestrates API + PostgreSQL only.
   A production deployment either adds a static host for `dist/` or a frontend image with nginx.
2. **Single-process rate limiter.** `RATE_LIMIT_PER_MINUTE` is enforced in-process (verified: 429 +
   `Retry-After` after the configured budget). Multiple workers multiply the effective limit.
3. **Shared history namespace.** Any holder of `API_KEY` sees every prediction. There is no per-user
   ownership, so history is not multi-tenant safe.
4. **Model is trusted, not sandboxed.** joblib artifacts are loaded from disk; artifact integrity is
   checked by version/feature-schema assertions, not by signature.
5. **No structured audit log of who predicted what** — only request ids in logs.

## 6. Missing capabilities (deliberately out of Phase 6 scope)

- User accounts / OAuth, per-user history partitioning.
- Distributed rate limiting (Redis) and multi-worker deployment.
- Model drift monitoring, canary deployment, model registry.
- Frontend i18n and a design-token contrast test in CI (axe is currently run manually, see
  `accessibility_report.md`).
- Departure-date input: **must stay absent** — the corpus has no departure date, so adding one would
  fabricate a feature the model was never trained on.

## 7. Recommendations

| Priority | Recommendation |
|---|---|
| Before staging | Add a frontend image + root compose file; keep the PostgreSQL healthcheck ordering |
| Before staging | Run axe + the API contract suite in CI (workflow already has the hooks) |
| Before production | Per-user authentication and ownership checks on `/api/v1/predictions` |
| Before production | External rate limiting and multi-worker uvicorn behind a proxy |
| Ongoing | Keep `checked-in` model version pinned via `EXPECTED_MODEL_VERSION` (already enforced) |

Nothing in this audit required rewriting working components; every fix above is additive and covered
by a regression test.
