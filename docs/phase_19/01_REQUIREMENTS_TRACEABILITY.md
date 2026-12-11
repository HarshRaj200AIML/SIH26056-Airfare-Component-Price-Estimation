# Phase 19 — Requirements Traceability

| # | Requirement | Implementation | Evidence |
|---|---|---|---|
| 1 | Use the real trained RandomForestRegressor | `PredictionExplanationService.explain` calls `ModelService.predict` and the existing `ExplanationService`; no new model | `pytest_phase19.txt`, `prediction_explanation_verification.json` |
| 2 | Use actual preprocessing | Reuses Phase 3 `FarePredictor.validate_payload` and `ExplanationService` (TreeExplainer on the transformed row) | `03_SHAP_ENGINE_AND_RECONCILIATION.md`, scenario checks |
| 3 | All 20 source features covered | Aggregation back from 75 transformed columns; `top_k=20` returns exactly the catalog set | 4 scenarios × feature-set checks |
| 4 | Explicit additivity with tolerance | `ExplanationReconciliation`, `RECONCILIATION_TOLERANCE_INR = 0.05` | 4 scenarios, all `within_tolerance=true`; canonical diff 0.00 |
| 5 | Show omitted remainder | `other_contributions_inr`, `contributions_omitted` | API response, frontend additivity line |
| 6 | Deterministic human explanation | `HumanExplanation` templates; `generated_by="deterministic_template"` | repeated calls byte-identical in unit tests; 3 assistant hashes stable |
| 7 | No causal claims | Caveat, disclaimer, wording (“model attributions”, “not causal”) | frontend tests, E2E `Not causal` |
| 8 | No weekday/month/seasonality | Wording and limitation list; no new features | `04_FEATURE_CATALOG.md`, `12_LIMITATIONS.md` |
| 9 | No live-fare claims | Assistant `live_fare` intent refuses; disclaimer | live acceptance check `assistant.live_refused` |
| 10 | Exact frontend disclaimer | `EXPLANATION_DISCLAIMER` in backend schema and page constant | unit test exact text; E2E exact text |
| 11 | Local grounded assistant | `ExplanationAssistant` rule engine; no network client | `06_GROUNDED_ASSISTANT.md` |
| 12 | Assistant cannot receive injected facts | `/ask` accepts only prediction inputs + question; recomputes server-side | schema `extra="forbid"`, route code |
| 13 | Unsupported questions refused | `unsupported` intent, `grounded=false`, no facts | E2E + live check |
| 14 | Frontend `/explain` experience | rewritten page: summary, reconciliation, prose, contributions, assistant, disclaimer | `08_FRONTEND_UX.md`, 2 E2E tests |
| 15 | Bounded batch explanations | `/explanations/batch`, 10 rows and 30 s defaults, order preserved, per-row errors | live batch checks, backend tests |
| 16 | Phase 18 integration on request only | `POST /batch-predictions/{job_id}/explanations`; normal prediction path unchanged | route + `batch_service.explanation_rows` |
| 17 | No path/secret leakage | sanitized public error type; live scan for paths/`.joblib`/tracebacks | `no_path_or_secret_leakage` check |
| 18 | Preserve model integrity | no model write; hash and canonical prediction rechecked | `model_hash.txt`, `integration` checks |
| 19 | Preserve existing tests | existing suites unchanged except Phase 19 test/fixture updates | full backend 346 passed; frontend 72 passed |
| 20 | No Git/deploy/cloud/paid service | none used | operations log |
| 21 | No Phase 20 work | none | scope review |
| 22 | Back up modified files, preserve CRLF | backups under `artifacts/phase_19/backups/20261127_153551`; TSX normalised to CRLF | `15_BACKUP_INVENTORY.md`, `file_inventory.json` |

## Absolute restrictions (verified)

- No `git` command was run; no commit, branch, reset or push.
- No deployment, domain, TLS or cloud resource was created.
- No paid service or external AI API was used.
- No functionality was deleted and no assertion was weakened.
- No model retraining, replacement or pipeline change.
- Postgres, Redis, Docker and Caddy are unavailable here and were not claimed as tested.
