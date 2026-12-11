# 15 — Final handover

**Phase 26 — Advanced Temporal Intelligence & Fare Trend Forecasting**
**Status: COMPLETE WITH LIMITATIONS**

## 1. Final status

COMPLETE WITH LIMITATIONS. All ten workstreams were delivered. Genuine chronological forecasting is
not possible from this corpus and is reported as
`TRUE_TIME_SERIES_FORECASTING_NOT_SUPPORTED_BY_CURRENT_DATA` in the API, the dashboard and these
documents. No blocker prevents the supported functionality from running.

## 2. Original Phase 3 model SHA-256

`da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` — verified unchanged, 8,153,468
bytes, canonical fare ₹3,390.58.

## 3. Historical dataset fingerprint

`c27377aa4451d4427794523f3292dd2c2dc312f29c6d880aef4df1dcf1aaf7a3` (24,683,279 bytes, 300,153 rows,
0 rejected). Split row-id hashes are recorded in `artifacts/phase_26/baseline.json`.

## 4. Historical analytics results

Median ₹7,425, mean ₹20,890, P25–P75 ₹4,783–₹42,521, sample σ ₹22,698, 123 IQR outliers (0.04 %).
Economy median ₹5,772 (n = 206,666); Business ₹53,164 (n = 93,487). Non-stop ₹4,499 vs 1 stop ₹7,959.
Full detail in `03_HISTORICAL_TREND_INTELLIGENCE.md` and `fare_distribution.json`.

## 5. Booking-window results

Seven buckets covering all 300,153 rows; medians from ₹16,572 (0–3 days) to ₹5,896 (46–60 days).
All adjacent IQRs overlap. Economy 0–3 ₹13,182 → 46–60 ₹4,499; Business ₹59,306 → ₹53,152. Descriptive
only: no causality, no waiting recommendation.

## 6. Route trend coverage

30/30 directional routes with full distributions, cabin/airline mix, per-route window curves and the
Phase 25 reliability category (23 HIGH, 3 MODERATE, 4 LOW). Hyderabad–Bangalore remains LOW with
test MAE ₹10,503.19 and 32.76 % interval coverage, surfaced first when sorting by MAE.

## 7. Airline trend coverage

6/6 carriers, with within-cabin comparison labels and sample counts. IndiGo and AirAsia show a lower
recorded Economy median; Vistara a higher one; the rest are similar. Four carriers have no Business
rows and are labelled `insufficient_evidence` for that cabin rather than fabricated.

## 8. Experimental model comparisons

| Experiment | Val MAE | Test MAE | Test RMSE | Test R² |
|------------|---------|----------|-----------|---------|
| Phase 3 (reference) | ₹2,773.20 | ₹2,613.28 | ₹4,739.32 | 0.953121 |
| HGB median | ₹2,780.78 | ₹2,628.72 | ₹4,604.24 | 0.955755 |
| HGB route holdout (6 unseen routes) | — | ₹4,291.36 | ₹6,836.75 | 0.907373 |
| Active model on the same held-out routes | — | ₹4,260.79 | ₹7,102.88 | 0.900021 |

No experiment beats the active model on validation MAE. None is promoted.

## 9. Forecast uncertainty results

Quantile P10/P90 band: 73.94 % empirical coverage at 80 % nominal (Business 70.97 %, Economy 75.20 %),
mean width ₹7,603.78, 13 quantile crossings. New conformal study: 80 % half-width ₹3,818.75 with
80.77 % coverage; 90 % half-width ₹7,384.10 with 89.39 % coverage. The band under-covers and is not
served.

## 10. Calibration methodology

Split-conformal absolute-residual widths calibrated on the **validation** split (n = 45,004) and
measured once on the untouched **test** split (n = 45,033). Exchangeability between the two
group-disjoint random samples is assumed and documented. Versioned as
`models/phase26/calibration/conformal_v1.json`. Phase 3 / Phase 25 served intervals are unchanged
(Economy ±₹1,871.15, Business ±₹9,971.65).

## 11. New API endpoints

Ten read-only GET endpoints under `/api/v1/temporal-intelligence`: `overview`, `fare-distribution`,
`booking-windows`, `routes`, `routes/{source}/{destination}`, `airlines`, `cabins`,
`forecast-research`, `data-limitations`, `experiments`. Pydantic models, bounded pagination, validated
filters, 404/422/503 semantics, no mutation route.

## 12. Frontend dashboard routes

`/temporal-intelligence` (lazy-loaded) plus a 19th sidebar entry "Temporal intelligence".

## 13. Existing-feature integration

Additive, read-only `HistoricalContextPanel` on the results page (route median + booking-window
context + explanation of why estimate and median differ). Buy/Wait, fare calendar, alerts and the
prediction response are unchanged; forecasts never drive a recommendation or an alert.

## 14. Backend test results

**556 passed, 0 failed, 14 skipped** (PostgreSQL-only tests; `TEST_POSTGRES_URL` unset), 100.12 s.
Phase 26 file: 30 passed. Phase 25 + 25.1 + 26 subset: 68 passed. Baseline before Phase 26: 526
passed / 14 skipped.

## 15. Frontend test results

**113 passed, 0 failed, 18 files** (~14–30 s). Baseline: 105 tests / 17 files. The 8 new tests cover
overview, charts, booking windows and filter, route detail and LOW warning, empty state, experiments
and calibration, limitation notice and API error state.

## 16. TypeScript and build

`npm run typecheck` clean; `npm run build` ✓ in 1.08 s with a 44.63 kB (11.27 kB gzip) page chunk.
Ruff on all new/changed Python: **All checks passed**.

## 17. Browser verification

Live at `http://127.0.0.1:5175/temporal-intelligence` against the API on 8011: seven section requests
200, no console errors, charts rendered. Desktop 1440 px `scrollWidth` 1425; mobile 390 px
`scrollWidth` 375 — no horizontal page scroll. Screenshots:
`artifacts/phase_26/dashboard-desktop-2.png`, `artifacts/phase_26/dashboard-mobile.png`. Playwright
is not configured in this repository, so E2E is reported **NOT AVAILABLE**.

## 18. Security findings

No mutating endpoint, no arbitrary path or model loading, no SQL, no secrets, no new dependency.
Bounded inputs and pagination; 405 on POST; 503 on missing evidence. No finding requires remediation.
See `13_SECURITY_AUDIT.md`.

## 19. Known limitations

No timestamps (so no calendar/seasonal/chronological forecast), cross-sectional comparisons only,
random split is not chronological validation, pooled curves are cabin-confounded, the quantile band
under-covers, experiments are not promoted, PostgreSQL and Playwright verification unavailable. See
`14_LIMITATIONS_AND_BLOCKERS.md`.

## 20. Files changed

Backend:

- `backend/app/services/temporal_intelligence/{__init__,stats,buckets,analytics}.py` (new)
- `backend/app/services/temporal_intelligence_service.py` (new)
- `backend/app/schemas/temporal_intelligence.py` (new)
- `backend/app/api/routes/temporal_intelligence.py` (new)
- `backend/app/ml/experiments/phase26/{__init__,experiments}.py` (new)
- `backend/scripts/phase26/run_phase26.py` (new)
- `backend/app/core/config.py` (adds `phase26_artifacts_dir`)
- `backend/app/main.py` (service + router wiring)
- `backend/tests/test_phase26_temporal.py` (new, 30 tests)

Frontend:

- `frontend/src/pages/TemporalIntelligencePage.tsx` + `.test.tsx` (new)
- `frontend/src/components/results/HistoricalContextPanel.tsx` (new)
- `frontend/src/pages/ResultsPage.tsx` (adds the panel)
- `frontend/src/lib/api/{types,endpoints}.ts` (Phase 26 types and calls)
- `frontend/src/App.tsx`, `frontend/src/components/layout/Sidebar.tsx`,
  `frontend/src/components/layout/AppShell.test.tsx` (route, nav, 18→19 link assertion)
- `frontend/src/tests/fixturesPhase26.ts` (new), `frontend/src/tests/server.ts` (handlers)

Evidence and docs:

- `artifacts/phase_26/*.json`, `artifacts/phase_26/*.png`, `artifacts/phase_26/final_report.json`
- `models/phase26/experiments/**`, `models/phase26/calibration/conformal_v1.json`
- `docs/phase_26/00…15`

Nothing under `models/phase3/` or `models/phase25/` was modified.

## 21. Original model remains active

Confirmed. The Phase 3 Random Forest serves every prediction; no Phase 26 artifact is loaded by the
API or referenced by the prediction path. Phase 25's served interval is still returned verbatim.

## 22. No Git commands

Confirmed. No Git command of any kind was executed, and no repository state was created or changed.

## 23. No deployment or infrastructure installation

Confirmed. No deployment, no cloud resource, no Docker/PostgreSQL/Redis, no paid service, no new
dependency, no scraping, no live fare source.

## 24. Phase 27 not started

Confirmed. No Phase 27 code, directory, document or plan exists in this workspace.

---

**Handover complete.** Rebuild evidence with
`PYTHONPATH=. ./.venv/Scripts/python.exe backend/scripts/phase26/run_phase26.py`; run the API with
`uvicorn backend.app.main:app`; open `/temporal-intelligence`.
