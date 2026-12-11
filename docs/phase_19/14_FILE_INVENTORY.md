# Phase 19 — File Inventory

## Backend — new

| Path | Purpose |
|---|---|
| `backend/app/schemas/explanation.py` | Phase 19 Pydantic contracts and exact disclaimer |
| `backend/app/services/prediction_explanation.py` | Explanation orchestration, reconciliation, prose, catalog, batch |
| `backend/app/services/explanation_assistant.py` | Deterministic grounded Q&A rules |
| `backend/app/api/routes/explanations.py` | Five explanation endpoints |
| `backend/tests/test_phase19_explanations.py` | 35 real-model tests |

## Backend — modified

| Path | Change |
|---|---|
| `backend/app/core/config.py` | Batch row/time limits |
| `backend/app/main.py` | Service wiring, router, rate-limit prefix, tag |
| `backend/app/api/routes/batch.py` | On-request row explanation endpoint |
| `backend/app/services/batch_service.py` | `explanation_rows()` |
| `backend/app/services/model_service.py` | Sanitized public error, internal `error_detail` |

## Frontend — new

| Path | Purpose |
|---|---|
| `frontend/src/components/explain/ExplanationAssistant.tsx` | Grounded Q&A panel |
| `frontend/src/tests/fixturesPhase19.ts` | Phase 19 MSW fixtures |

## Frontend — modified

| Path | Change |
|---|---|
| `frontend/src/lib/api/types.ts` | Phase 19 contracts |
| `frontend/src/lib/api/endpoints.ts` | New API methods and guards |
| `frontend/src/pages/ExplainPage.tsx` | Reconciled explanation UI |
| `frontend/src/pages/ExplainPage.test.tsx` | 7 Phase 19 tests |
| `frontend/src/tests/server.ts` | MSW handlers for explain/ask |

## QA

| Path | Purpose |
|---|---|
| `qa/e2e/explanations.spec.ts` | Real-browser Phase 19 journey |

## Documentation

`docs/phase_19/00_PHASE_19_OVERVIEW.md` through `18_HANDOVER.md`.

## Evidence and scripts

| Path | Purpose |
|---|---|
| `artifacts/phase_19/baseline/baseline.json` | Pre-change model, schema and prediction baseline |
| `artifacts/phase_19/backups/20261127_153551/` | Backups of every modified pre-existing file |
| `artifacts/phase_19/evidence/prediction_explanation_verification.json` | 68 live acceptance checks |
| `artifacts/phase_19/evidence/pytest_phase19.txt` | 35 passed |
| `artifacts/phase_19/backend_full_20261127_155521.log` | Full backend run |
| `artifacts/phase_19/frontend_tests.log` | 72 passed |
| `artifacts/phase_19/evidence/e2e_results_full.json` | Playwright JSON report (18 passed) |
| `artifacts/phase_19/evidence/benchmark_phase19.json` | Latency samples |
| `artifacts/phase_19/evidence/model_hash.txt` | Model SHA-256 |
| `artifacts/phase_19/evidence/bandit.txt` | 0 findings |
| `artifacts/phase_19/evidence/npm-audit-prod.json` | 0 vulnerabilities |
| `artifacts/phase_19/evidence/pip-audit.json` | 8 upstream advisory entries |
| `artifacts/phase_19/scripts/verify_phase19.py` | Live verification script |
| `artifacts/phase_19/scripts/collect_evidence.py` | Evidence collector |
| `artifacts/phase_19/scripts/patch_frontend.py` | MSW wiring + CRLF normalisation |
| `artifacts/phase_19/canonical_explanation_live.json` | Live `top_k=12` response |
| `artifacts/phase_19/api_run.log`, `vite_run.log` | Dev server logs |

Machine-readable path/size inventory: `artifacts/phase_19/evidence/file_inventory.json`.
