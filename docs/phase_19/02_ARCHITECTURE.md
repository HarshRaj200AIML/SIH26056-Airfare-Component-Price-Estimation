# Phase 19 — Architecture

## Request flow

```
Browser (/explain)
  │  POST /api/v1/explanations/predict  {itinerary, top_k}
  ▼
FastAPI route (explanations.py)
  │  run_in_threadpool (SHAP is CPU-bound)
  ▼
PredictionExplanationService
  ├─ ModelService.predict            → point estimate + conformal interval
  ├─ FarePredictor.validate_payload  → validated categories + warnings
  ├─ ExplanationService.explain      → TreeExplainer on the transformed row
  ├─ feature aggregation             → 75 transformed columns → 20 source features
  ├─ _reconciliation                 → additivity check at 0.05 INR
  └─ _human                          → deterministic prose templates
  ▼
PredictionExplanationResponse
  {prediction, baseline, contributions, other, reconciliation, human, method, disclaimer}
```

The assistant path is identical except that `PredictionExplanationService.ask` recomputes the
explanation from the submitted itinerary before applying the rule engine. The browser cannot submit
contributions, baseline values or conclusions.

## Components

| File | Responsibility |
|---|---|
| `backend/app/schemas/explanation.py` | Pydantic contracts, exact disclaimer, reconciliation/human/answer/batch models |
| `backend/app/services/prediction_explanation.py` | Orchestration, reconciliation, prose, catalog, health, batch, Phase 18 rows |
| `backend/app/services/explanation_assistant.py` | Deterministic intent rules and fixed limitations |
| `backend/app/api/routes/explanations.py` | Five explanation endpoints, threadpool execution, API-key gate on batch |
| `backend/app/api/routes/batch.py` | On-request row explanations for a Phase 18 job |
| `backend/app/services/batch_service.py` | `explanation_rows()` selects stored rows and maps errors |
| `backend/app/main.py` | Wires the service, router, rate-limit prefix and OpenAPI tag |
| `backend/app/core/config.py` | `explanation_max_batch_rows=10`, `explanation_max_batch_seconds=30` |
| `frontend/src/lib/api/types.ts` | Typed mirror of the Phase 19 response contracts |
| `frontend/src/lib/api/endpoints.ts` | `explainPrediction`, `askExplanation`, runtime guards |
| `frontend/src/pages/ExplainPage.tsx` | Reconciled explanation experience |
| `frontend/src/components/explain/ExplanationAssistant.tsx` | Suggested questions, question form, grounded answer states |

## Design decisions

1. **Wrap, do not replace.** The existing `/api/v1/predict/explain` and `ExplanationService` remain
   untouched. Phase 19 adds a richer contract and keeps the old endpoint working for existing tests.
2. **One prediction.** `ModelService.predict` is called once; the explanation service is reused with
   the same validated row, so the displayed estimate and the SHAP baseline belong to the same input.
3. **Server-side grounding.** `/ask` takes prediction inputs, not explanation facts. This removes the
   entire class of client-injected-fact failures.
4. **Deterministic prose over generation.** No LLM is used for either the human narrative or the
   assistant. The same explanation always produces the same words.
5. **Explicit failure state.** A response whose reconstruction is outside tolerance is still returned
   with `within_tolerance=false`; the UI labels the explanation unavailable for decisions instead of
   hiding the discrepancy.
6. **Batch is bounded twice.** Row count and wall-clock duration are both capped, and per-row errors
   preserve the requested order.
7. **Phase 18 pays no SHAP cost.** Batch predictions do not compute explanations; rows are explained
   only when the user calls the dedicated endpoint.

## Concurrency and limits

- SHAP and prediction run in `run_in_threadpool`, not on the event loop.
- The existing per-IP rate limiter covers the `/api/v1/explanations` prefix.
- `POST /explanations/batch` also depends on `require_api_key`, which is a no-op when no key is
  configured and enforced when one is.
- The explanation cache remains the existing `ExplanationService` cache (`explanation_cache_size`,
  default 256). A cached explanation is labelled `explanation_cached=true`; it is never presented as
  freshly computed.
- Batch defaults: 10 rows, 30 seconds. Both are reported by `GET /explanations/health`.
