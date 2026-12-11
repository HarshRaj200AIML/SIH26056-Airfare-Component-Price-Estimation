# Phase 26 — Advanced Temporal Intelligence & Fare Trend Forecasting

**Status: COMPLETE WITH LIMITATIONS**

Phase 26 adds historical fare analytics, booking-window intelligence, route and airline trend views,
an isolated forecasting research programme, a forecast-uncertainty study and a read-only dashboard at
`/temporal-intelligence`. It does **not** add a time-series forecasting capability, because the corpus
contains no timestamps. That limitation is stated by the API, the UI and this documentation.

The Phase 3 Random Forest (`models/phase3/best_model.joblib`) remains the only active prediction
model. Every Phase 26 model is an isolated research artifact; nothing was promoted.

## Capability statement

```
TRUE_TIME_SERIES_FORECASTING_NOT_SUPPORTED_BY_CURRENT_DATA
```

`days_left` is a **booking window** (days before departure), not a date. The corpus has no departure
date, no booking timestamp and no observation period, so calendar, seasonal, year-over-year and
genuine chronological fare forecasting cannot be produced from it. The supported capabilities are
descriptive: fare distributions, booking-window comparisons, route comparisons, airline comparisons
and cabin comparisons, all over recorded observations.

## Ten workstreams

| # | Workstream | Status | Where |
|---|------------|--------|-------|
| 1 | Historical trend intelligence | Delivered | `backend/app/services/temporal_intelligence/`, `artifacts/phase_26/fare_distribution.json` |
| 2 | Booking-window analysis | Delivered | `buckets.py`, `booking_windows.json`, `/booking-windows` |
| 3 | Experimental fare trend forecasting | Delivered as research; no time-series target possible | `backend/app/ml/experiments/phase26/`, `models/phase26/`, `05_FORECAST_RESEARCH.md` |
| 4 | Route trend intelligence | Delivered (30 routes) | `analytics.routes()`, `routes.json`, `/routes` |
| 5 | Airline trend analysis | Delivered (6 carriers) | `analytics.airlines()`, `airlines.json`, `/airlines` |
| 6 | Forecast uncertainty engine | Delivered as research (quantile + conformal study) | `models/phase26/calibration/conformal_v1.json`, `08_FORECAST_UNCERTAINTY.md` |
| 7 | Interactive trend dashboard | Delivered | `frontend/src/pages/TemporalIntelligencePage.tsx` |
| 8 | Existing prediction integration | Delivered (results page context only) | `frontend/src/components/results/HistoricalContextPanel.tsx` |
| 9 | Testing and verification | Delivered | `backend/tests/test_phase26_temporal.py`, `TemporalIntelligencePage.test.tsx`, `12_TEST_RESULTS.md` |
| 10 | Documentation and handover | Delivered | this directory |

## Data used

| Item | Value |
|------|-------|
| Source corpus | `kaggle_flight_price_prediction_2022.csv` |
| SHA-256 | `c27377aa4451d4427794523f3292dd2c2dc312f29c6d880aef4df1dcf1aaf7a3` |
| Rows | 300,153 (210,116 train / 45,004 validation / 45,033 test) |
| Rejected rows | 0 |
| Features (prepared) | 42 columns, 20 model features |
| Routes / airlines / cabins | 30 / 6 / 2 |
| `days_left` range | 1–49 |
| Prepared cache | `artifacts/phase_24/cache/prepared_phase24.joblib` (reused, not rebuilt) |

The analytics read all 300,153 rows because they are descriptive statistics of recorded flights, not
model evaluation. Model metrics are quoted only for the recorded test split.

## How the evidence is built

```bash
PYTHONPATH=. ./.venv/Scripts/python.exe backend/scripts/phase26/run_phase26.py
```

The script verifies the Phase 3 hash and size before doing anything, refuses to continue if either
changed, writes `artifacts/phase_26/*.json`, and writes experimental models and calibration under
`models/phase26/`. It never writes to `models/phase3/` and never promotes an experiment.

Measured build: **30.17 s** total (descriptive analytics plus three experiment fits on a deterministic
120,000-row subsample).

## What was deliberately not done

- No booking dates, weekdays, months or seasons were synthesised from `days_left`.
- No live fares were claimed and no airline site was scraped.
- No 99 % accuracy claim and no R²-as-accuracy claim.
- No test-set tuning: calibration uses validation, test is reporting only.
- No change to Phase 3 preprocessing, features, artifacts or served intervals.
- No change to Buy/Wait recommendations or alert semantics.
- No deployment, no Git command, no new service.

## Related phases

Phase 25 provides the reliability categories and the served conformal interval used here for route
context. Phase 26 joins its per-route and per-airline test-split evidence read-only; it does not
recompute or replace it.

Continue with `01_BASELINE_AUDIT.md`.
