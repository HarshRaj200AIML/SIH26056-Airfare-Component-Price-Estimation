# 18 — Final Handover and Limitations

**Status:** **PHASE 21 — COMPLETE.**  
All 17 acceptance criteria are satisfied. Known pre-existing failure/advisories and the backup-process deviation are documented below; they are not hidden or converted into passes.

## 1. Dashboard URL

Local preview: **http://127.0.0.1:5175/model-evaluation**  
API base: **http://127.0.0.1:8011/api/v1/model-evaluation**

The Vite dev server (PID 34292 when last checked) and local FastAPI server were left running. The final API process was restarted with the normal rate-limit configuration after the benchmark-only high-limit run.

## 2. API endpoints

```text
GET /api/v1/model-evaluation/overview
GET /api/v1/model-evaluation/models
GET /api/v1/model-evaluation/comparison
GET /api/v1/model-evaluation/routes
GET /api/v1/model-evaluation/airlines
GET /api/v1/model-evaluation/cabins
GET /api/v1/model-evaluation/residuals
GET /api/v1/model-evaluation/experiments
GET /api/v1/model-evaluation/limitations
```

Route/airline support candidate, search, sort, order, limit (1–100) and offset. Cabins support candidate and bounded pagination. See `05_BACKEND_API.md`.

## 3. Files created

Backend:
- `backend/app/schemas/model_evaluation.py`
- `backend/app/services/model_evaluation_service.py`
- `backend/app/api/routes/model_evaluation.py`
- `backend/tests/test_phase21_model_evaluation.py`

Frontend:
- `frontend/src/pages/ModelEvaluationPage.tsx`
- `frontend/src/pages/ModelEvaluationPage.test.tsx`
- `frontend/src/tests/fixturesPhase21.ts`

QA:
- `qa/e2e/model-evaluation.spec.ts`

Documentation/evidence:
- `docs/phase_21/00`–`18`
- `artifacts/phase_21/` (logs, evidence JSON, screenshots, benchmark/verification scripts, backups)

## 4. Files modified

- `backend/app/core/config.py` — `phase20_artifacts_dir` setting and path validator.
- `backend/app/core/exceptions.py` — `EvaluationDataUnavailableError` (503).
- `backend/app/main.py` — service construction, router, API tag, rate-limit prefix.
- `frontend/src/App.tsx` — lazy `/model-evaluation` route.
- `frontend/src/components/layout/Sidebar.tsx` — navigation link.
- `frontend/src/components/layout/AppShell.test.tsx` — nav count 14→15 plus link assertion.
- `frontend/src/lib/api/types.ts` — evaluation contracts.
- `frontend/src/lib/api/endpoints.ts` — nine typed GET wrappers.
- `frontend/src/tests/server.ts` — nine MSW handlers.
- `qa/e2e/journeys.spec.ts` — reachability list includes the dashboard.
- `qa/e2e/responsive.spec.ts` — tablet route list includes the dashboard.

No Phase 3 model, Phase 20 artifact, training pipeline, batch service or explanation service was modified.

## 5. Backups

Location: `artifacts/phase_21/backups/20261128_phase21/final/`

It contains restoration snapshots of all 11 modified existing files, plus `SHA256SUMS.txt` at `artifacts/phase_21/backups/20261128_phase21/SHA256SUMS.txt`.

**Process deviation:** the pre-edit copy step was missed before the first edits. These are post-edit restoration snapshots, not pre-change originals. This does not affect the acceptance criteria, but it is a genuine failure of the “back up before modifying” workspace rule and is reported rather than concealed.

## 6. Actual metrics source

All metrics come from the immutable Phase 20 evidence:

- `artifacts/phase_20/model_comparison.csv`
- `artifacts/phase_20/segment_metrics.csv`
- `artifacts/phase_20/metadata/selection.json`
- `artifacts/phase_20/metadata/residuals.json`
- `artifacts/phase_20/metadata/test_results.json`
- `artifacts/phase_20/metadata/cv_baseline.json`
- candidate metadata under `artifacts/phase_20/metadata/`
- `artifacts/phase_20/baseline/baseline.json`
- `artifacts/phase_20/data/dataset_audit.json`
- `artifacts/phase_20/evidence/performance.json`

Traceability is documented in `03_METRIC_SOURCE_TRACEABILITY.md`. The independent verifier is `artifacts/phase_21/verify_dashboard.py`.

## 7. Model statuses

- **Active:** Original Random Forest (`original_random_forest`), approved, test MAE ₹2,613.28, RMSE ₹4,739.32, R² 0.953121.
- **Experimental / not approved:** HistGradientBoosting, Tuned Random Forest, Extra Trees, Gradient Boosting.
- HistGradientBoosting has the best aggregate test MAE/RMSE/R² but is not approved.

## 8. Route analysis result

30 recorded routes. HGB is better on 15 and worse on 15. Largest HGB regressions: Delhi–Hyderabad (+15.04%), Kolkata–Chennai (+35.47%), Delhi–Chennai (+19.08%). Largest improvements: Hyderabad–Bangalore (−13.02%), Chennai–Hyderabad (−8.90%), Hyderabad–Mumbai (−9.64%). Hyderabad–Bangalore remains a documented weak route: original ₹10,503.19 MAE, HGB ₹9,136.10.

## 9. Airline analysis result

6 recorded airlines. HGB better on Air India (−5.01%) and Vistara (−1.75%); worse on AirAsia (+12.14%), SpiceJet (+8.86%), IndiGo (+7.82%) and Go First (+2.20%). These are error slices, not airline pricing claims.

## 10. Cabin analysis result

Business: original ₹5,931.71 → HGB ₹5,691.60 (−4.05%). Economy: original ₹1,203.68 → HGB ₹1,260.13 (**+4.69% worse**). The regression is explicitly highlighted in the UI.

## 11. Residual analysis result

Recorded aggregate residuals for 45,033 test rows. Original RF median absolute error ₹1,098.40, P90 ₹7,186.82, mean bias +₹297.78. HGB median ₹1,146.54, P90 ₹7,507.69, mean bias +₹368.45. P90/P99 percentile chart and 10 price-decile chart are real. Per-row histogram and actual-vs-predicted are **unavailable** and labelled as such because Phase 20 did not persist raw rows.

## 12. Backend tests

- Dedicated Phase 21: **21 passed**, exit 0 (`logs/phase21_backend.log`).
- Full suite: **384 passed, 10 skipped, 1 known failure**, exit 1 (`logs/backend_full.log`).
- Known failure: `test_model_loading.py::test_model_info_has_no_paths_or_secrets`, caused by absent legacy `reports/phase3/bias_by_cabin.csv` and `error_by_route.csv`. Pre-existing and unchanged.
- Skips: PostgreSQL integration suite (no server available).

## 13. Frontend tests

**82 passed / 13 files**, exit 0. Dashboard contributes 10 tests covering all required sections, statuses, error/empty states, search and accessibility (`logs/frontend_tests.log`).

## 14. Typecheck/build

`npm run typecheck`: exit **0**.  
`npm run build`: exit **0**; dashboard chunk 55.81 kB / 13.78 kB gzip. Logs: `frontend_typecheck.log`, `frontend_build.log`.

## 15. Playwright E2E

**20 passed**, exit 0 (`logs/playwright_full.log`). Includes real-backend dashboard journey, Phase 18 batch, Phase 19 explanations, sidebar reachability/refresh, tablet overflow check and mobile navigation. Dashboard screenshot: `artifacts/phase_21/e2e_model_evaluation.png`.

## 16. Security audit

- Bandit: **0 findings**, exit 0.
- npm audit production: **0 vulnerabilities**, exit 0.
- pip-audit: **8 pre-existing advisory entries in 3 packages**, exit 1 (pyarrow 21.0.0, pytest 8.4.2, black 25.12.0). No requirements/lockfile change.
- `/model-evaluation` is public read-only aggregate evidence, rate-limited, with no path/secret leakage and no model load (enforced by tests).

## 17. Performance benchmark

30 samples per endpoint: medians 14.92–15.70 ms, P95 17.01–27.75 ms. API payloads 798 B–8,781 B. API process working set 250.5 MiB including the loaded model. Benchmark used a temporary high rate limit only to permit 270+ requests; code unchanged and final server restored to normal limit. Full table in `15_SECURITY_AND_PERFORMANCE.md` and `logs/performance.json`.

## 18. Phase 18 regression

Focused backend: **37 passed**, exit 0. Full E2E CSV and XLSX batch journeys passed. No Phase 18 code was modified.

## 19. Phase 19 regression

Focused backend: **35 passed**, exit 0. Full E2E grounded-explanation journey and empty/batch-reachability journey passed. No Phase 19 code was modified.

## 20. Phase 20 artifact integrity

`06_final_integrity.py`: **11/11 checks true**, exit 0. Original model SHA `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4`, size 8,153,468. `selection.json` SHA `2050db0af6e2cb7d949536aee7b46556dca50c6aa2fe3e34f2253f5c5694fab2`. No Phase 20 artifact edited.

## 21. Remaining limitations / outstanding blockers

1. **Known pre-existing backend failure** described above; not caused by Phase 21, not fixed by weakening tests.
2. **pip-audit advisories** pre-existing; not remediated in this phase because that would change project dependencies outside the request.
3. **Raw residual rows absent**; histogram and actual-vs-predicted cannot be produced without re-running test predictions, which this read-only phase forbids.
4. **Single holdout split, single 2022 corpus, no calendar dates**; test metrics are not a production forecast guarantee.
5. **PostgreSQL/Redis/Docker/Caddy not tested**; unavailable in this environment.
6. **Backup process deviation**: post-edit snapshots instead of pre-edit copies. Functional rollback still possible from `backups/.../final/`, but the required ordering was not followed.
7. The app remains a local dev preview; no deployment was performed.

## Acceptance criteria

| # | Criterion | Result |
|---:|---|---|
| 1 | Dashboard uses actual Phase 20 evidence | **PASS** — all values traced and independently verified |
| 2 | All five models represented | **PASS** — `models.json`, table/charts |
| 3 | Original model clearly active | **PASS** — status from `selection.json`, text statement |
| 4 | Experimental models labelled | **PASS** — `Experimental · not approved` |
| 5 | HGB not falsely approved | **PASS** — `approved: false`, tests |
| 6 | Metrics match source | **PASS** — all 5×MAE/RMSE/R² exact |
| 7 | Route/airline/cabin use real results | **PASS** — 30/6/2 recorded rows |
| 8 | Residual charts use real data | **PASS** — percentiles/deciles; raw charts honestly unavailable |
| 9 | Missing data honestly handled | **PASS** — structured unavailable states |
| 10 | Selection rationale accurate | **PASS** — four guards + actual deltas |
| 11 | APIs read-only | **PASS** — GET only, no writes |
| 12 | No training through dashboard | **PASS** — no fit/load; tests enforce |
| 13 | Phase 18 functional | **PASS** — 37 focused + E2E |
| 14 | Phase 19 functional | **PASS** — 35 focused + E2E |
| 15 | Phase 20 artifacts unchanged | **PASS** — 11/11 integrity, hashes |
| 16 | Full regression executed | **PASS** — backend/frontend/build/E2E/audits |
| 17 | Documentation/evidence complete | **PASS** — 19 reports + artifacts |

**PHASE 21 — COMPLETE.**
