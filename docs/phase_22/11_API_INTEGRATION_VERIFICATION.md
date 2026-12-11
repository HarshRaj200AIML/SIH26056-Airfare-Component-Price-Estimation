# Phase 22 — 11 API Integration Verification

Source of truth: the live OpenAPI document captured from the running server
(`artifacts/phase_22/evidence/openapi.json`) — **55 paths / 59 operations**.

## Route summary

**Unprefixed:** `GET /` , `GET /health` , `GET /ready`

**`/api/v1` — prediction and model**
`POST /predict` · `POST /predict/explain` · `GET /predictions` · `GET /predictions/{id}` ·
`GET /model-info`

**Catalog:** `GET /airlines` · `GET /routes` · `GET /cabins` · `GET /stops`

**Decision & intelligence**
`POST /advice` · `POST /fare-calendar` · `POST /routes/optimize` · `GET /routes/alternatives` ·
`POST /anomalies/detect` · `GET /anomalies/history` · `GET /anomalies/summary` ·
`POST /eco/estimate` · `POST /eco/compare` · `GET /eco/methodology`

**Alerts:** `GET|POST /alerts` · `GET|PATCH|DELETE /alerts/{id}` · `POST /alerts/evaluate` ·
`POST /alerts/{id}/evaluate` · `GET /alerts/{id}/events` · `GET /notifications`

**Batch (Phase 18):** `GET /batch-predictions/limits` · `GET /batch-predictions/template` ·
`POST /batch-predictions/upload` · `GET|DELETE /batch-predictions/{job_id}` ·
`GET .../preview` · `POST .../validate` · `POST .../predict` · `GET .../results` · `GET .../errors` ·
`GET .../download/{csv,xlsx,errors}` · `POST .../explanations`

**Explanations (Phase 19):** `POST /explanations/predict` · `POST /explanations/ask` ·
`POST /explanations/batch` · `GET /explanations/features` · `GET /explanations/health`

**Model evaluation (Phase 21):** `GET /model-evaluation/{overview,models,comparison,routes,
airlines,cabins,residuals,experiments,limitations}`

## Contract checks

| Check | Result |
|---|---|
| Every frontend page’s endpoint exists in OpenAPI | yes (cross-checked against `src/lib/api/endpoints.ts`) |
| Prefix and versioning | all data routes under `/api/v1`; health probes unprefixed by design |
| Request schemas | `extra="forbid"` on prediction/explanation payloads — unknown field → 422 (verified) |
| Response envelope | `{success, request_id, …}` on success; `{success:false, error:{code,message,details}, request_id}` on failure |
| Error leakage | generic handler returns no traceback, path or secret (verified on 404/422) |
| Rate limiting | expensive prefixes protected; all Phase 22 calls stayed within the 120/min budget |
| CORS | foreign origin gets no `Access-Control-Allow-Origin`; configured origin echoed |
| Documentation exposure | `/docs`, `/redoc`, `/openapi.json` available in development only |
| Duplicate routes | none found — each capability has a single canonical path |

## Integration defects found

One: `/model-info` could omit its documented weak-segment disclosure when the Phase 3 route CSV is
absent. Fixed in `backend/app/services/model_service.py` (report 14). No other missing route,
incorrect URL, schema mismatch or stale contract was found.

## Schema consistency notes

The frontend consumes the fields the backend actually returns; no page depends on mock-only fields.
Batch preview uses `preview` + `validation`, results use `summary.predicted_rows`, advice uses
lowercase `decision` values, and alerts use the four documented `alert_type` enum values. These were
confirmed live, not assumed.
