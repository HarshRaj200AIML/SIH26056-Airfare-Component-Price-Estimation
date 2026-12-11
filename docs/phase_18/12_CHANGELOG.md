# Phase 18 changelog

## Added
* `backend/app/schemas/batch.py` — request/response models.
* `backend/app/services/batch_columns.py` — inputs, aliases, fare columns, mapping, template.
* `backend/app/services/batch_parsing.py` — safe CSV/XLSX parsing with limits and stable codes.
* `backend/app/services/batch_validation.py` — row classification via the real predictor.
* `backend/app/services/batch_store.py` — bounded, expiring, owner-scoped in-memory jobs.
* `backend/app/services/batch_service.py` — orchestration, prediction, stats, distribution, exports.
* `backend/app/services/batch_export.py` — CSV/XLSX exports with formula-injection guarding.
* `backend/app/api/routes/batch.py` — 11 endpoints under `/api/v1/batch-predictions`.
* `backend/tests/test_phase18_batch.py` — 37 tests.
* `frontend/src/pages/BatchPredictionPage.tsx`, `frontend/src/components/batch/*`,
  `frontend/src/lib/download.ts` — five-screen flow.
* `frontend/src/pages/BatchPredictionPage.test.tsx`, `frontend/src/tests/fixturesPhase18.ts` — 5 tests.
* `qa/e2e/batch.spec.ts`, fixtures, `qa/phase18_smoke.py`, `qa/bench_phase18_batch.py`.
* `docs/phase_18/00…18`, `artifacts/phase_18/evidence/*`.

## Changed
* `backend/app/core/config.py` — nine `batch_*` settings, all bounded defaults.
* `backend/app/core/middleware.py` — `BodySizeLimitMiddleware` accepts `path_limits`; `_limit_for`
  chooses the limit per path. Behaviour for existing paths is unchanged (global cap).
* `backend/app/main.py` — register the batch router, construct `app.state.batch_service`, add the
  batch tag, add the batch prefix to rate limiting, define `prefix` before middleware, and give only
  the upload path a larger body limit.
* `backend/requirements.txt` — `openpyxl>=3.1,<4.0`, `python-multipart>=0.0.9,<1.0`.
* `frontend/src/lib/api/types.ts` — batch types.
* `frontend/src/lib/api/endpoints.ts` — batch methods (including mapping revalidation) +
  per-request timeout + blob helper.
* `frontend/src/lib/api/client.ts` — attach `X-API-Key` to batch paths too.
* `frontend/src/tests/server.ts` — MSW handlers for batch endpoints.
* `frontend/src/App.tsx` — lazy `/batch` route.
* `frontend/src/components/layout/Sidebar.tsx` — “Batch prediction” nav item.
* `frontend/src/components/layout/AppShell.test.tsx` — nav link count 13 → 14 and the new href check.

## Unchanged
The model files, Phase 3 predictor, `PredictionService`, existing routes, earlier docs/artifacts, and
all prior tests other than the navigation count that necessarily changed.
