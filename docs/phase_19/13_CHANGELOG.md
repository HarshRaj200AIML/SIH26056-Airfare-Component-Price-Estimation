# Phase 19 — Changelog

## Added

### Backend

- `backend/app/schemas/explanation.py` — Phase 19 contracts: reconciliation, human explanation,
  feature catalog, health, answer, bounded batch and Phase 18 row explanations; exact disclaimer.
- `backend/app/services/prediction_explanation.py` — orchestration over the existing model,
  predictor validation and `ExplanationService`; reconciliation, deterministic prose, catalog,
  health, batch and row explanations.
- `backend/app/services/explanation_assistant.py` — deterministic grounded intent rules and fixed
  limitations.
- `backend/app/api/routes/explanations.py` — `POST /predict`, `POST /batch`, `POST /ask`,
  `GET /features`, `GET /health`.
- `backend/tests/test_phase19_explanations.py` — 35 tests against the real model.

### Frontend

- `frontend/src/components/explain/ExplanationAssistant.tsx` — grounded Q&A panel.
- `frontend/src/tests/fixturesPhase19.ts` — canonical explanation and answer fixtures.

### QA

- `qa/e2e/explanations.spec.ts` — real predict → explain → ask journey plus empty/batch checks.

### Documentation and evidence

- `docs/phase_19/00`–`18`.
- `artifacts/phase_19/` baseline, backups, logs, scripts and evidence.

## Modified

### Backend

- `backend/app/core/config.py` — added `explanation_max_batch_rows=10` and
  `explanation_max_batch_seconds=30`.
- `backend/app/main.py` — wired `PredictionExplanationService`, the explanations router, rate-limit
  prefix and OpenAPI tag.
- `backend/app/api/routes/batch.py` — added `POST /{job_id}/explanations`.
- `backend/app/services/batch_service.py` — added `explanation_rows()`.
- `backend/app/services/model_service.py` — sanitized public model error; full detail retained in
  logs/internal `error_detail`.

### Frontend

- `frontend/src/lib/api/types.ts` — Phase 19 response/request types.
- `frontend/src/lib/api/endpoints.ts` — `explainPrediction`, `askExplanation`, runtime guards.
- `frontend/src/pages/ExplainPage.tsx` — rewritten for the reconciled contract, prose, assistant and
  exact disclaimer.
- `frontend/src/pages/ExplainPage.test.tsx` — updated to the Phase 19 endpoint plus assistant tests.
- `frontend/src/tests/server.ts` — MSW handlers for predict/ask.

## Unchanged

- Model artifact and feature pipeline (hash and canonical prediction rechecked).
- Phase 18 batch prediction behavior and UI.
- Existing `/api/v1/predict/explain` contract.
- Requirements, lockfiles and dependency versions.

## Fixes made during the phase

- Assistant omitted-remainder wording now describes aggregated omitted features correctly.
- Degraded-model API errors no longer expose filesystem paths; the full message stays in logs.
- The Phase 19 backend test fixture uses `days_left=100` to assert an `OUT_OF_SUPPORT` validation
  path instead of relying on an unrelated failure.
