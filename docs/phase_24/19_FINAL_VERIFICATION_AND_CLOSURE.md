# Phase 24 — Final verification and closure

Date: 2026-12-02. Scope: independent verification of the Phase 24 research deliverables. No feature work, no
training, no deployment, no Git command, no Phase 25 work.

**Status: PASS with documented limitations.** Every acceptance criterion in §11 was met except three UI states
that were not triggered live and one documented documentation-vs-implementation gap (both listed in §16).

Evidence directory: `artifacts/phase_24/final_verification/`

| File | Contents |
| --- | --- |
| `baseline_state.json` | process/port state and file hashes captured before any verification step |
| `integrity_and_governance.json` | Phase 3 model, 11 candidate artifacts, governance cross-checks |
| `api_smoke_tests.json` | 17 live HTTP checks with status codes and sanitized bodies |
| `frontend_verification.json` | browser measurements, states, console/network summary |
| `frontend/desktop_1440_fixed.png` | page at 1440 × 900 |
| `frontend/mobile_390_fixed.png` | page at 390 × 844 (after the layout fix) |
| `frontend/error_state_api_down.png` | API-error state with the backend stopped |
| `frontend/mobile_390.png`, `mobile_390_top.png`, `desktop_1440.png` | pre-fix captures kept for the before/after record |

---

## 1. Workspace verification

* Active workspace: `C:\Users\harsh\.freebuff\worktrees\25f26004\1994606e75b1bcfd744d51b36209f5f339c8c465e7765f33`.
  All work below happened inside it; nothing outside was read or written.
* Documentation audited: `docs/phase_24/00…17`, `reports/phase24/phase24_report.md`,
  `artifacts/phase_24/`, `backend/app/ml/experiments/phase24/`, the research API
  (`backend/app/api/routes/model_research.py`, `backend/app/services/model_research_service.py`,
  `backend/app/schemas/model_research.py`), the page (`frontend/src/pages/ModelResearchPage.tsx`, its API
  bindings, sidebar entry and route), the Phase 3 manifest (`models/phase3/manifest.json`) and the Phase 22
  QA report.
* No Git command was run at any point (this includes read-only `git status`/`git diff`).
* Three documentation/implementatation mismatches were found and are recorded in §16; no documented feature
  was assumed to work before it was exercised.

## 2. Original model hash verification

| Check | Result |
| --- | --- |
| `models/phase3/best_model.joblib` exists | PASS |
| SHA-256 | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` — exact match |
| Size | 8,153,468 bytes — matches the manifest |
| Loads through the production loader | PASS (`ModelService.load()` → status `ready`) |
| Canonical Economy prediction | `predicted_fare = 3390.58`, interval 1519.43 – 5261.73 — reproduces the documented value |
| Feature schema / preprocessing | unchanged (20 features, same pipeline; Phase 3 code untouched) |

The model file was only read, never saved. The prediction was produced by `ModelService.predict()`, which
returns the predictor payload directly (top-level `predicted_fare`), not the HTTP envelope.

## 3. Candidate artifact verification

* `models/phase24/experiments/` holds **35 experiment directories**, of which **11 persist a `model.joblib`**
  (baseline, 8 finalists, ensemble, frozen, plus the CV re-fit). The other 24 are screening fits that were
  never persisted — by design.
* All 11 artifacts: SHA-256 and byte size match the values declared in their `manifest.json`, and every
  directory carries `manifest.json` + `metrics.json` + `record.json`.
* Every record reports `status_active_model: "experimental_not_active"`; none is marked active or promoted.
* Isolation: the only Phase 24 reference in `backend/app` is
  `ModelResearchService(settings.phase24_artifacts_dir)` in `backend/app/main.py`; the prediction path never
  touches `models/phase24`, and the research service only reads CSV/JSON evidence — it never loads a
  `model.joblib`.
* No candidate was loaded, retrained or regenerated during verification.

## 4. Backend restart result

Two project-owned restarts were required, both on the documented port `127.0.0.1:8011`:

1. After the research router was added — the running process predated it.
2. After the nullable-cell fix in `ModelResearchService._coerce_row` and again after the ruff cleanup.

Method: stop the identified uvicorn process only (no pattern kills), restart with
`python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8011`, log to
`artifacts/phase_24/logs/api_server.log`. `/health` returned 200, `/openapi.json` listed the six
`model-research` paths. No configuration change; no unrelated process was touched.

## 5. Six API endpoint results

Live over HTTP against `http://127.0.0.1:8011`, 17 checks, **0 failures** (re-run successfully against the
final process):

| # | Endpoint | Status | Verified |
| --- | --- | --- | --- |
| 1 | `GET /api/v1/model-research/overview` | 200 | frozen/baseline blocks, improvement, 35 experiments, `promotion: "NONE …"`, `active_model_unchanged.unchanged = true` |
| 2 | `GET /api/v1/model-research/experiments` | 200 | `total 35`, pagination `limit/offset` honoured, stage filter narrows the set |
| 3 | `GET /api/v1/model-research/experiments/{id}` | 200 | item + `comparison_row` + `rank_movement`; unknown id → **404** `NOT_FOUND` |
| 4 | `GET /api/v1/model-research/comparison` | 200 | 35 rows, stages `{baseline, screen, final, ensemble, frozen}`, only baseline+frozen carry test values |
| 5 | `GET /api/v1/model-research/segments` | 200 | route dimension 25 rows; unknown dimension → **422** `UNSUPPORTED_REQUEST` |
| 6 | `GET /api/v1/model-research/leaderboard` | 200 | full bundle matches `leaderboard.json` |

Cross-checks against persisted artifacts: frozen validation MAE 2759.5547, test MAE 2604.838, test RMSE
4770.0993, test R² 0.952510; Hyderabad–Bangalore n=1450, MAE 10944.69, bias +10622.1404; validation
improvement −13.6425 INR (−0.492 %); promotion text contains `NONE`.

Robustness:

* **503 `RESEARCH_DATA_UNAVAILABLE`** — not reachable on the live server, which has evidence. Verified
  in-process with `TestClient` + `make_settings(phase24_artifacts_dir=<empty dir>)`; the response is the
  documented 503 error envelope. Recorded as such, not as a live check.
* **Path traversal** — `../../…` and encoded variants in `{experiment_id}` return 404; no arbitrary file read,
  no arbitrary model load. The service resolves ids against the recorded evidence index only.
* **OpenAPI surface** — exactly six `model-research` paths; all `GET`; no request body anywhere, so there is no
  write, upload or training surface.
* No secrets or credentials are present in any response.

## 6. Frontend browser verification

Page opened in a real Chromium browser (Freebuff Desktop local browser) at
`http://127.0.0.1:5175/model-research`, against the live API through the Vite proxy.

| Check | Result |
| --- | --- |
| Page loads, no blank screen | PASS — H1 "Model research", eyebrow "Phase 24 · Research" |
| Navigation entry | PASS — 17 sidebar links, "Model research" present and active |
| Overview metrics from live API | PASS — banner "Experimental · experimental not active", active sha256 prefix `da384bc6d5e99c77`, 4 stat cards |
| Experiment list | PASS — comparison table renders 35 rows |
| Experiment detail | **NOT PRESENT** — the page has no detail panel (§16) |
| Model comparison | PASS — frozen vs baseline table, 7 metric rows |
| Segment metrics | PASS — 25 route rows; switching the dimension to `airline` refetched and rendered 6 rows (Vistara, Air India, SpiceJet) |
| Leaderboard | PARTIAL — rank-stability table (24 rows) renders; there is no separate leaderboard panel (§16) |
| Loading state | NOT TRIGGERED live (skeleton branch exists; local responses < 300 ms) |
| Empty state | NOT TRIGGERED live (real evidence is never empty; `EmptyState` branches exist) |
| API error state | PASS — with the backend stopped: `role=alert`, "The service returned HTTP 502", `HTTP_ERROR · HTTP 502`, "Try again" button, sidebar intact, no blank screen |
| 503 unavailable state | NOT TRIGGERED live — routed through the same `ErrorState` as the 502 case; 503 body verified at API level |
| Refresh | PASS — reload repopulates all four tables |
| Retry after recovery | PASS — backend restarted, "Try again" restored all data |
| Live-model / promoted labels | PASS — banner says Phase 3 remains active, "promotion: NONE", candidates labelled experimental |
| Responsive layout | PASS at 1440 px and 390 px (§7) |

## 7. Desktop/mobile layout verification

* **Desktop 1440 × 900** — `documentElement.scrollWidth 1425 = clientWidth 1425`, no horizontal overflow,
  4 tables. Screenshot `frontend/desktop_1440_fixed.png`.
* **Mobile 390 × 844** — initially `scrollWidth 521` vs `clientWidth 375`: a real ~146 px horizontal page
  overflow with a bottom scrollbar. Diagnosis by hiding subtrees: the cause was the frozen-candidate card
  description, which interpolated the 66-character experiment id
  (`p24_frozen_random_forest_random_forest_max_samples_0.7_…`). With no break opportunity that token forced a
  504 px min-content width on the header, and the page grew with it. The tables were never the cause — all
  four sit in `overflow-x: auto` wrappers and scroll inside their cards.
* After the fix: `scrollWidth 375 = clientWidth 375`, `window.scrollTo(300, …)` leaves `scrollX = 0`, tables
  still scroll internally. Screenshot `frontend/mobile_390_fixed.png` (pre-fix captures kept for comparison).

## 8. Browser console results

* No application errors. Only Vite connect/HMR debug lines and the React DevTools hint.
* The only console errors ever seen were five `Failed to load resource: … 502` entries produced deliberately
  while the backend was stopped for the error-state test; they disappeared after recovery, and no request
  failed afterwards.
* Network: every request 200/304 outside the deliberate outage; the segment dimension change issued
  `/api/v1/model-research/segments?dimension=airline&limit=25&offset=0` → 200.

## 9. Model governance verification

| Expected | Observed | Verdict |
| --- | --- | --- |
| Frozen candidate = Random Forest `max_samples=0.7` | `p24_frozen_random_forest_random_forest_max_samples_0.7_06f5b5d3` | match |
| Validation MAE ₹2,759.5547 | 2759.5547 | match |
| Test MAE ≈ ₹2,604.84 | 2604.838 | match |
| Test RMSE worse by ₹30.78 | 4770.0993 vs 4739.3159 → +30.7834 | match |
| Test R² worse by 0.000611 | 0.952510 vs 0.953121 → −0.000611 | match |
| Hyderabad–Bangalore MAE ₹10,944.69 | 10944.69 (n = 1450) | match |
| Hyderabad–Bangalore bias +₹10,622.14 | +10622.1404 | match |
| No candidate promoted | `promotion: "NONE …"`, every record `experimental_not_active` | confirmed |
| Phase 3 Random Forest still active | hash and canonical prediction unchanged; prediction path untouched | confirmed |
| Research page labels candidates experimental | banner + per-row status badges | confirmed |
| No test metric used as an objective | ranking rule is validation MAE; `analysis.rank_candidates` ignores test | confirmed |
| No "99 % accuracy" claim | page says R² is not an accuracy percentage; no such string in page, API or docs | confirmed |

The baseline re-fit reproduces Phase 3 exactly (test MAE 2613.2787, RMSE 4739.3159, R² 0.953121, delta 0) and
the all-cabins Hyderabad–Bangalore reference reproduces 10503.1901 / +10170.1763.

## 10. Backend regression results

| Command | Exit | Result |
| --- | --- | --- |
| `pytest backend/tests -q -rs` | 0 | **470 passed, 14 skipped** (168.79 s) |
| `pytest backend/tests/test_phase24_study.py backend/tests/test_phase24_research_api.py -q` | 0 | **27 passed** |
| `pytest test_phase18_batch, test_phase19_explanations, test_phase20_optimization, test_phase21_model_evaluation -q` | 0 | **110 passed** |
| `run_phase24.py --stage report` | 0 | re-emitted the report artifacts unchanged |

The 14 skips are the pre-existing PostgreSQL integration tests (`TEST_POSTGRES_URL` unset) — skipped, not
passed; PostgreSQL behaviour remains NOT VERIFIED in this environment.

## 11. Frontend regression results

| Command | Exit | Result |
| --- | --- | --- |
| `npx vitest run` | 0 | **91 passed / 15 files**, 0 failed |
| `npm run typecheck` (`tsc -b --noEmit`) | 0 | clean |
| `npm run build` | 0 | built in 865 ms |

## 12. Typecheck/build results

Both clean, and re-run after the final source edit (`ModelResearchPage.tsx`). Build output sizes unchanged
apart from the page chunk.

## 13. Playwright results

**NOT AVAILABLE.** The repository has no `playwright.config.*`, no `frontend/e2e`/`tests/e2e` directory and no
Playwright script in `frontend/package.json`, so there is no E2E suite to run. Installing Playwright is out of
scope for a verification-only phase (§1.6). The `/model-research` browser smoke test was therefore performed
manually through the browser tools described in §6–§8.

## 14. Security checks

* Traversal probes against `{experiment_id}` → 404, no file read, no model load.
* The research service resolves experiment ids against recorded evidence only; there is no user-supplied path
  or artifact-loading parameter anywhere in the six endpoints.
* All endpoints are `GET` with no body; nothing is written by the API.
* No secrets, tokens or credentials in responses, evidence files or logs.
* Rate limiting: the router is included in the existing rate-limit prefix list (unchanged by this phase).
* `ruff check` on the Phase 24 modules is clean (§15). No dependency was installed.

## 15. Files changed

Only what the verification found necessary; each change is behaviour-preserving or a one-line defect fix, each
was followed by the affected tests.

| File | Why | Regression coverage |
| --- | --- | --- |
| `backend/app/services/model_research_service.py` | `_coerce_row` serialised unevaluated `test_mae` cells as `""` instead of `null`, and left `"True"/"False"` as strings. Empty cells now become `null`, those two literals become JSON booleans; text columns untouched. This is an API-contract wart, not a behaviour change for evaluated rows. | `test_unevaluated_test_metrics_are_null_not_empty_string` (new), `test_segments_flag_small_samples` strengthened with boolean assertions |
| `backend/tests/test_phase24_research_api.py` | The two tests above (14 tests in the file now). | — |
| `frontend/src/pages/ModelResearchPage.tsx` | The frozen card interpolated the 66-character experiment id into its `CardHeader` description; with no break opportunity it forced a 504 px min-content width and produced a ~146 px horizontal page overflow at 390 px. The id now renders as a `break-all` line in the card body; the description is a fixed sentence. | `keeps the long experiment id breakable so narrow layouts do not overflow` (new) |
| `frontend/src/pages/ModelResearchPage.test.tsx` | The test above (5 tests in the file now). | — |
| `backend/app/ml/experiments/phase24/*.py`, `backend/scripts/phase24/run_phase24.py` | `ruff check --fix` plus five manual fixes for the repository's configured rule set (import order, `datetime.UTC`, redundant `int()` casts, unused `noqa`, `[*a, b]` instead of concatenation, one unused loop variable, one unused local, one `%` format). 41 findings → 0. No logic change; `--stage report` re-run and the Phase 24 tests re-ran afterwards. | `test_phase24_study.py` (13 tests), full backend suite |
| `docs/phase_24/{13,14,15,17}_*.md` | Keep the documentation truthful after the three corrections and the verification counts. | — |
| `docs/phase_24/19_FINAL_VERIFICATION_AND_CLOSURE.md` | This document. | — |

No model artifact, no database schema, no API route/schema signature, no preprocessing or feature contract and
no unrelated file was modified. Phase 3 code was not touched.

**Before/after evidence for the layout defect:** `frontend/mobile_390.png` (scrollWidth 521, visible bottom
scrollbar) vs `frontend/mobile_390_fixed.png` (scrollWidth 375, none).

## 16. Remaining limitations

1. **No experiment-detail UI and no standalone leaderboard panel.** The page renders overview, comparison,
   segments, the Hyderabad–Bangalore card, the protocol card and rank stability; the `experiments/{id}` and
   `leaderboard` endpoints are verified at API level only. Adding expert-level detail views is feature work and
   was deliberately not done in a verification phase.
2. **Three UI states not triggered live:** loading skeletons (local API answers in < 300 ms), empty state (real
   evidence is never empty) and the 503 card (the live server has evidence; 503 is covered by
   `TestClient`). They exist in code and are covered indirectly by the shared `ErrorState`/`EmptyState`
   components, but were not observed in a browser.
3. **Playwright is not configured**, so there is no automated E2E regression suite; browser verification was
   manual.
4. **PostgreSQL integration tests remain skipped** (`TEST_POSTGRES_URL` unset); PostgreSQL behaviour is NOT
   VERIFIED.
5. **Repository-wide lint is not clean** (60 findings in `backend/app`, 112 in `frontend/src`) — pre-existing,
   unrelated to Phase 24, untouched. The Phase 24 modules themselves are clean.
6. Optional libraries xgboost / lightgbm / catboost / optuna / pyarrow / psutil remain NOT AVAILABLE by design;
   nothing was installed.
7. The 390 px page shows no horizontal scrollbar but the wide tables require in-card horizontal scrolling on a
   phone — readable but not a mobile-optimised table layout.

## 17. Final Phase 24 status

* Phase 3 model integrity: **PASS** (hash, size, loader, canonical prediction).
* Candidate artifact integrity: **PASS** (11/11 hashes and sizes match, none active, none promoted).
* Active model: **Phase 3 Random Forest, unchanged**.
* Six live research endpoints: **PASS** (17 checks, 0 failures).
* Real-browser `/model-research`: **PASS with the gaps in §16**.
* Browser console: **clean** of application errors.
* Backend: **470 passed / 14 skipped**; frontend **91 passed**; typecheck and build **clean**; Phase 24 lint
  **clean**.
* Documentation: reconciled with the evidence (this document plus the updates listed in §15).

**Phase 24 is closed as COMPLETE with the limitations in §16.** No Git command, no deployment, no cloud
resource and no paid infrastructure operation was performed, and no model was retrained.

## 18. Phase 25 readiness recommendation

Phase 24 leaves the project in a verified, unchanged production state: the Phase 3 Random Forest is still the
active model and no Phase 24 candidate was promoted. The evidence supports a future phase but does not demand
one for correctness.

Recommended next-phase content, in priority order:

1. **Feature work over model work** — the residual is concentrated in premium cabins, one route and the
   last-minute window (route × cabin interaction, fare-tier signal).
2. **Install LightGBM/XGBoost with approval and run the same harness with Optuna** (fixed seed, fixed budget)
   — Phase 3's LightGBM was within 0.05 % validation MAE, the most plausible place a real gain exists.
3. **Cross-family ensembling** (Random Forest + HistGradientBoosting) rather than within-family.
4. **Repeated or nested validation** before any future promotion decision, plus a segment-level promotion
   criterion so a global 0.3 % gain cannot hide a worsened weak segment.
5. Optional, small: the experiment-detail and leaderboard UI panels, and a Playwright smoke suite.

Phase 25 has **not** been started.
