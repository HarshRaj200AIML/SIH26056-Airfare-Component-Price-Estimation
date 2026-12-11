# 04 — Dashboard Architecture

## Route and navigation

- Frontend route: **`/model-evaluation`**, lazy-loaded in `frontend/src/App.tsx`.
- Sidebar entry: **Model evaluation** (Telescope icon), placed after **About the model**.
- Backend prefix: **`/api/v1/model-evaluation`**.
- Authentication: public read-only, consistent with `/model-info`; aggregate evidence contains no user data. The existing rate limiter covers the new prefix.
- No new dependency was added.

## Data flow

```text
Phase 20 evidence (immutable JSON/CSV)
        │
        ▼
ModelEvaluationService (backend, cached, no model loading)
        │
        ▼
Typed FastAPI routes + Pydantic response schemas
        │
        ▼
React useAsync hooks (abortable, real loading/error states)
        │
        ├── Overview cards / selection guards
        ├── Recharts comparison bars (MAE, RMSE, R², CV, validation)
        ├── Sortable five-model table
        ├── Route search/sort/pagination
        ├── Airline search/sort/pagination
        ├── Cabin table and Economy regression callout
        ├── Residual percentile/decile charts + explicit unavailable states
        ├── Recorded experiment history
        └── Dataset facts / limitations
```

## Backend modules

| File | Purpose |
|---|---|
| `backend/app/schemas/model_evaluation.py` | Pydantic response contracts |
| `backend/app/services/model_evaluation_service.py` | Read-only evidence parsing, caching, shaping |
| `backend/app/api/routes/model_evaluation.py` | Nine GET endpoints and query validation |
| `backend/app/core/config.py` | `phase20_artifacts_dir` setting and path resolution |
| `backend/app/core/exceptions.py` | `EvaluationDataUnavailableError` (503) |
| `backend/app/main.py` | Service construction, router registration, API tag, rate-limit prefix |

The service caches parsed evidence in a process-local dictionary behind an `RLock`, so repeated requests do not re-read files. There is no model artifact cache, because no model artifact is read.

## Frontend modules

| File | Purpose |
|---|---|
| `frontend/src/pages/ModelEvaluationPage.tsx` | Dashboard UI and charts |
| `frontend/src/pages/ModelEvaluationPage.test.tsx` | Ten dashboard tests |
| `frontend/src/lib/api/types.ts` | Evaluation response contracts |
| `frontend/src/lib/api/endpoints.ts` | Typed GET wrappers |
| `frontend/src/tests/fixturesPhase21.ts` | Test-only doubles generated from real evidence |
| `frontend/src/tests/server.ts` | MSW handlers for the nine endpoints |
| `frontend/src/App.tsx`, `Sidebar.tsx` | Lazy route and navigation |
| `qa/e2e/model-evaluation.spec.ts` | Real-backend E2E journey |

## Deliberate design choices

1. **No candidate model loading.** The requirement explicitly forbids loading every candidate just to show metrics. The dashboard reads descriptive metadata and CSVs only.
2. **No combined model score.** No documented composite methodology exists, so the dashboard shows separate metric comparisons and a sortable table.
3. **Test and validation kept separate.** Charts and labels distinguish CV, validation and test.
4. **HGB is never labelled approved.** The API status is derived from `selection.json:selected`, and the UI shows `Experimental · not approved`.
5. **Unavailable is a first-class state.** Residual histogram and actual-vs-predicted cards explain why Phase 20 cannot support them.
6. **Bounded UI.** Route/airline endpoints cap `limit` at 100; the UI requests 8 at a time and paginates. Charts use fixed sets of 5 models, 10 deciles and 5 percentile rows.
7. **Evidence provenance.** The API returns `source: "phase_20"` and a note that no training occurs; the UI repeats the read-only provenance.

## Responsive/accessibility structure

- Single-column sections on mobile; comparison charts switch to two columns from `lg`.
- Tables use horizontal wrappers; mobile navigation uses the existing drawer.
- Every chart is a labelled `role="img"` with a plain-language summary; data is also available in adjacent tables.
- Every table has a `<caption>`.
- Status is conveyed by text badges, not colour alone.
- Loading uses labelled skeletons; errors use the existing `ErrorState`; empty results use `EmptyState`.

## Source changes

Created:
- `backend/app/schemas/model_evaluation.py`
- `backend/app/services/model_evaluation_service.py`
- `backend/app/api/routes/model_evaluation.py`
- `backend/tests/test_phase21_model_evaluation.py`
- `frontend/src/pages/ModelEvaluationPage.tsx`
- `frontend/src/pages/ModelEvaluationPage.test.tsx`
- `frontend/src/tests/fixturesPhase21.ts`
- `qa/e2e/model-evaluation.spec.ts`

Modified:
- `backend/app/core/config.py`
- `backend/app/core/exceptions.py`
- `backend/app/main.py`
- `frontend/src/App.tsx`
- `frontend/src/components/layout/Sidebar.tsx`
- `frontend/src/components/layout/AppShell.test.tsx`
- `frontend/src/lib/api/types.ts`
- `frontend/src/lib/api/endpoints.ts`
- `frontend/src/tests/server.ts`
- `qa/e2e/journeys.spec.ts`
- `qa/e2e/responsive.spec.ts`
