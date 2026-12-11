# Phase 25 — Final Handover

## 1. Phase 25 status

**COMPLETE WITH LIMITATIONS.** Route reliability, uncertainty, conformal calibration, OOD,
confidence and fallback are implemented, tested and visible in the UI; the binding limitations are
Business under-coverage (78.39 % at 80 %), the disclosed Hyderabad→Bangalore Business weakness, no
Playwright suite in the repository, and skipped PostgreSQL integration tests.

## 2. Original model SHA-256

`da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` — unchanged, 8,153,468 bytes,
`phase3-v1.0.0`. Canonical benchmark still ₹3,390.58.

## 3. Route reliability coverage

30 directional routes evaluated from recorded test residuals: 30 supported, 0 insufficient,
0 limited, 4 weak. Airports 6/6, airlines 6, cabins 2, route+airline 160, route+cabin 60,
route+airline+cabin 210.

## 4. Segment sample sufficiency

Buckets `<30 / 30–99 / 100–499 / 500+` (configurable in `backend/app/ml/reliability/config.py`).
Segments below the minimum are flagged, never dropped. In this corpus every route clears 30 rows;
the smallest segment class is the 4 rare route+airline pairs (< 30 training rows), reported as
`rare` OOD.

## 5. Calibration methodology

Split conformal, absolute residuals, Mondrian by cabin, calibrated on the **validation** split
(45,004 rows), measured on the **test** split (45,033 rows), never fed back. Levels 80/90/95 %.
Artifact: `models/phase25/calibration/conformal_v1.json`; Phase 3 artifact untouched.

## 6. Empirical interval coverage

| Configuration | Coverage |
| --- | --- |
| Served 80 % cabin widths, corpus-wide | 81.92 % |
| Economy 80 % | 83.42 % |
| Business 80 % | 78.39 % |
| Economy 90 % / 95 % | 90.87 % / 95.64 % |
| Business 90 % / 95 % | 87.04 % / 98.47 % |
| Single global 80 % width (not served) | 79.35 % (43.92 % on Business) |

## 7. OOD detection results

Input-side only, four kinds (invalid / unseen / rare / unusual) with dimension, value and training
reference per flag. Reference profile: 6 airlines, 6+6 cities, 2 cabins, 30 routes, 176
route-airline pairs (4 rare), duration 80–1,715 min, days_left 2–49. Known itinerary → no flags;
unknown airline/city/cabin → `unseen`/`invalid` high; unseen route and rare pair → medium; numeric
outliers → medium, high beyond 3 IQR.

## 8. Fallback decision results

Six outcomes, fixed evaluation order, pure function of the evidence. Warnings never remove a
prediction; only schema-invalid input does. Benchmark itinerary → `PREDICTION_AVAILABLE`;
Hyderabad→Bangalore → `PREDICTION_WITH_WARNING` (`LOW`); missing calibration →
`CALIBRATION_UNAVAILABLE`; unknown route → `INSUFFICIENT_ROUTE_EVIDENCE`; high-severity OOD →
`OOD_WARNING`.

## 9. Route-specific model experiments

One bounded experiment: Business-cabin refit `p25_cabin_business` (66,269 train rows). Validation
MAE ₹6,203.22 vs global ₹6,153.71 → +₹49.52 **worse**; test ₹5,849.39 vs ₹5,931.71 (−₹82.32). Two
signals disagree on a toy margin; validation is the selection split, so it was **not activated**.
No per-route model was trained (weakest route has 4,901 rows < 5,000 threshold). Recommendation
recorded verbatim: retain the global Phase 3 Random Forest.

## 10. Hyderabad–Bangalore Business analysis

All cabins: n = 1,450, MAE ₹10,503.19, bias +₹10,170.18 (reproduces Phase 3). Business: n = 979,
MAE ₹15,057.34, bias +₹14,906.73, 98.0 % over-predicted, coverage 7.76 %, residual p05 already
+₹9,591.94 → a one-sided level problem, not noise. Disclosed on the dashboard, in the API and in
predictions. Not fixed, not promised.

## 11. API endpoint verification

All 8 `/api/v1/reliability/*` endpoints returned `200` against the live server; unknown route
`404`; invalid dimension `422`; prediction returns the reliability block and the unchanged fare.

## 12. Frontend browser verification

`/route-reliability` verified at 1440×900 and 390×844: no page overflow, tables scroll inside
containers, no console errors, overview numbers match the API, route selection works, HB
disclosure correct. `/predict` → `/results` shows the reliability panel with HIGH, 360
observations, MAE ₹739.89. Screenshots under `artifacts/phase_25/evidence/frontend/`.

## 13. Backend regression

`515 passed, 14 skipped` (PostgreSQL tests skipped, no server installed). Phase 25 subset: 45
passed. Ruff on all new/changed Phase 25 files: clean.

## 14. Frontend regression

`104 passed` across 17 files (Phase 24 baseline was 91/16 — the difference is the 13 new Phase 25
tests).

## 15. Typecheck / build

`tsc -b --noEmit` clean; `npm run build` → `✓ built in 801ms`.

## 16. Security findings

No SAST/DAST tool is configured in the repository, so no scanner result is claimed. Manual review:
read-only evidence, write guard on artifact paths, model-hash guard, no API path parameters, no
secrets, no absolute local paths in responses, no DB writes.

## 17. Known limitations

Business 78.39 % coverage at 80 % nominal; exchangeability (no temporal guarantee); recorded-2022
corpus only; per-route widths measured but not served; HB remains weak; thresholds are operational;
₹0.06/₹1.24 quantile difference vs Phase 3; older ₹5,232 Business note is stale; Playwright not
available; PostgreSQL tests skipped. Full list in
[15_LIMITATIONS_AND_BLOCKERS.md](15_LIMITATIONS_AND_BLOCKERS.md).

## 18. Files changed / added

**Backend (new)**
`backend/app/ml/reliability/{__init__,config,metrics,calibration,ood,decisions,build}.py`,
`backend/app/services/reliability_service.py`, `backend/app/schemas/reliability.py`,
`backend/app/api/routes/reliability.py`, `backend/scripts/phase25/run_phase25.py`,
`backend/tests/test_phase25_reliability.py`, `backend/tests/test_phase25_reliability_api.py`.

**Backend (edited)**
`backend/app/main.py` (router, tag, rate-limit prefix, lifespan),
`backend/app/core/config.py` (two settings), `backend/app/core/exceptions.py`
(`ReliabilityDataUnavailableError`), `backend/app/services/prediction_service.py` (optional
reliability), `backend/app/schemas/response.py` (optional field).

**Frontend (new)**
`src/pages/RouteReliabilityPage.tsx`, `src/components/results/ReliabilityPanel.tsx`,
`src/tests/fixturesPhase25.ts`, `src/pages/RouteReliabilityPage.test.tsx`,
`src/components/results/ReliabilityPanel.test.tsx`.

**Frontend (edited)**
`src/lib/api/types.ts`, `src/lib/api/endpoints.ts`, `src/App.tsx`,
`src/components/layout/Sidebar.tsx`, `src/components/layout/AppShell.test.tsx`,
`src/pages/ResultsPage.tsx`, `src/tests/server.ts`.

**Evidence / artifacts (new)**
`artifacts/phase_25/` (baseline, overview, calibration, ood_profile, route_model_research,
route_calibration_research, hyderabad_bangalore, evidence_version, segments/*.json ×8, routes.csv,
logs, evidence/frontend screenshots), `models/phase25/calibration/conformal_v1.json`,
`models/phase25/experiments/p25_cabin_business/model.joblib`, `docs/phase_25/00…16`.

**Untouched:** `models/phase3/**`, preprocessing and feature schema, Phase 24 candidates, database.

## 19. Active model confirmation

The Original Phase 3 Random Forest remains the only active model. Its hash is verified on every
build and asserted by tests; `models/phase25/` is never loaded by the serving path.

## 20. Phase 26

**Not started.** No Phase 26 code, artifact, route or document exists.

## 21. Governance confirmation

No Git command was executed (including read-only ones). No deployment, cloud resource, hosting,
domain, certificate, paid infrastructure, PostgreSQL/Redis/Docker install, or model promotion was
performed. All evidence is reproducible locally with the commands in
[14_TEST_RESULTS.md](14_TEST_RESULTS.md).

## How to run

```bash
# backend (from repository root)
PYTHONPATH=. ./.venv/Scripts/python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8011
# frontend
cd frontend && npm run dev -- --host 127.0.0.1 --port 5175
# rebuild evidence (~44 s)
PYTHONPATH=. PYTHONIOENCODING=utf-8 ./.venv/Scripts/python.exe backend/scripts/phase25/run_phase25.py
```

Open `http://127.0.0.1:5175/route-reliability`, or submit a prediction and read the reliability
panel under the interval.
