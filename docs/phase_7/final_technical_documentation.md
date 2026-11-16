# SIH26056 — Final Technical Documentation
## Airfare Component Price Estimation

Every figure below is taken from this repository's executed artefacts (`docs/phase_2`–`docs/phase_6`,
`models/phase3/*.json`, `/api/v1/model-info`). Where something is unknown, it says so.

---

## 1. Project abstract

Indian domestic airfares vary with route, carrier, cabin, stops, journey duration and how far ahead the
ticket is bought. SIH26056 asks for a system that estimates the **airfare component** of a trip from
those features. This project delivers an end-to-end system: an audited 300,153-row public dataset, a
Random Forest regressor (test MAE **₹2,613.28**, R² **0.9531**) with SHAP explanations and calibrated
conformal prediction intervals, a FastAPI service on PostgreSQL, and a React frontend with a
seven-route user interface. It is a **historical-pattern estimator**, not a live fare or booking engine.

## 2. Problem statement

Given `source_city`, `destination_city`, `airline`, `stops`, `cabin`, journey `duration` and
`days_left` (booking window), estimate the fare in INR, state how uncertain that estimate is, explain
which inputs drove it, and keep an auditable history of estimates.

Known data gap that shapes everything: the corpus has **no departure date and no booking timestamp**, so
calendar/seasonality cannot be modelled and no future-date accuracy claim is possible.

## 3. Proposed solution

| Component | Choice | Why |
|---|---|---|
| Data | Kaggle *Flight Price Prediction* (CC0), 300,153 × 12 → 42 engineered columns, 20 model features | public, licensed, large enough for a stable holdout |
| Model | Random Forest (bagging) on 20 features | best validation MAE among 11 candidates, robust to unscaled mixes of numeric/categorical features |
| Uncertainty | Split conformal, **Mondrian by cabin** | distribution-free coverage per cabin; 80 % nominal → **81.92 %** measured on test |
| Explainability | SHAP TreeExplainer, served with additivity check | per-prediction attributions that reconstruct the estimate exactly |
| API | FastAPI + SQLAlchemy 2 + Alembic | typed schemas, automatic OpenAPI, migrations |
| DB | PostgreSQL 16 (SQLite for some dev paths) | real persistence, types, constraints, concurrency |
| UI | React 19 + TypeScript + Vite + Tailwind | fast, typed, responsive, no mocked data |

## 4. System architecture

```
React SPA (7 routes) → /api (same-origin proxy)
   → FastAPI middleware (request id, size cap, rate limit, CORS, API key)
   → routers/v1 → prediction_service (schema + model allowlists)
   → model_loader (single load per worker) → sklearn pipeline
   → conformal calibrator → JSON envelope
   → SQLAlchemy repository → PostgreSQL prediction_history
```

Evidence of the running system: 12 OpenAPI paths, 114 backend tests, 41/41 contract checks, 5 browser
journeys, PostgreSQL integration suite (8 tests), 0 request failures at 50 concurrent users.

## 5. Data pipeline (Phase 2)

Acquisition with SHA-256 verification → profiling → cleaning → rule validation → feature engineering →
group-disjoint split (train 210,116 / validation 45,004 / test 45,033) → leakage audit → export.
Quality score 65/100 (grade C) driven by two structural gaps, not dirty data: no departure date and no
booking timestamp. Booking-window signal: **incremental R² 0.071** over route×cabin×airline×duration cell
means; within-itinerary Spearman ρ median −0.5507 (fares rise as departure approaches, 224 of 235 groups).

## 6. ML methodology (Phase 3)

- 11 candidates compared on validation MAE (linear, ridge, lasso, dummy, gradient boosting, XGBoost,
  LightGBM, CatBoost, Random Forest, Extra Trees, Random Forest on log-target).
- Random Forest selected on **validation** MAE; the test split was touched once, for reporting.
- Target: fare in INR. Categoricals: one-hot/ordinal per the saved `feature_schema.json`; numeric
  standardisation inside the pipeline so the artefact is self-contained.

## 7. Model comparison (reported honestly)

| Model | Selection metric | Outcome |
|---|---|---|
| **Random Forest** | validation MAE | **selected** (`phase3-v1.0.0`) |
| LightGBM | validation MAE | competitive alternative; second-best family, not chosen |
| XGBoost / CatBoost / Extra Trees | validation MAE | evaluated, worse on validation |
| Linear / Ridge / Lasso / Dummy | validation MAE | baselines, clearly worse |

Per-model scorecards are committed as `models/phase3/candidates/*.json`; the full comparison table is in
`docs/phase_3`.

## 8. Evaluation metrics (test split, n = 45,033)

| Metric | Value |
|---|---|
| MAE | **₹2,613.28** |
| RMSE | ₹4,739.32 |
| R² | **0.9531** |
| MDAPE | 11.77 % |
| P90 absolute error | ₹7,186.82 |
| Mean error (bias) | +₹297.78 |

Intervals: 80 % nominal, **81.92 %** empirical coverage; half-width ₹1,871.15 (Economy, 83.42 %
coverage) and ₹9,971.65 (Business, 78.39 % coverage). Business is wider and slightly under-covered —
stated, not hidden.

## 9. Backend architecture

43 modules: `core` (config, logging, middleware, exceptions), `api/routers/v1` (predict, explain,
history, catalog, model info, health), `services` (prediction, explanation, model), `database`
(engine, session, repository), `schemas` (Pydantic v2), `ml` (loader, calibrator).
Production behaviour verified in Phase 7: 2 workers, JSON logs with `request_id`, `/ready` 503 on
dependency loss, predictions still served when the database is down (`persisted:false`), 401/200 on the
shared history key.

## 10. Frontend architecture

Seven routes — dashboard, predict, results, explainability, history, model card, API status — plus an
in-app 404. Typed API client (axios, 20 s timeout, `X-API-Key` from storage for history only), runtime
response guards, error boundary, skeleton/error states, accessible chart with a table equivalent,
keyboard-operable drawer, 0 px horizontal overflow at 390×844 / 768×1024 / 1440×900.

## 11. API documentation

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | service card + disclaimer |
| GET | `/health`, `/ready` | liveness, readiness |
| GET | `/api/v1/airlines`, `/routes`, `/cabins`, `/stops` | model-supported catalogs |
| POST | `/api/v1/predict` | fare + conformal interval |
| POST | `/api/v1/predict/explain` | SHAP contributions + reconstruction |
| GET | `/api/v1/predictions`, `/predictions/{id}` | paginated history (shared key) |
| GET | `/api/v1/model-info` | model card + metrics |

Errors are a stable envelope `{success, request_id, error{code, message, details}}`; 18 negative cases
are regression-tested. Interactive docs at `/docs`.

## 12. Database schema

`prediction_history` (PostgreSQL): `id`, `request_id` (unique), `airline`, `source_city`,
`destination_city`, `duration_hours numeric(5,2)`, `stops smallint`, `days_left smallint`, `cabin`,
`predicted_fare numeric(12,2)`, `lower_bound`, `upper_bound`, `model_version`, `latency_ms numeric(10,3)`,
`created_at timestamptz`; CHECKs `days_left >= 1`, `predicted_fare > 0`; 4 indexes. One Alembic revision
(`0001_create_prediction_history`); upgrade/downgrade round trip verified.

## 13. Deployment architecture

Static SPA behind TLS edge → same-origin `/api` → 2+ uvicorn workers → private PostgreSQL; model
artefact mounted read-only and version-pinned. Staging verified as a process deployment on this host;
container runtime unverified (no Docker socket). Full detail in `deployment_architecture.md`,
`backend_deployment.md`, `frontend_deployment.md`.

## 14. Security considerations

Verified: no secrets in repo or bundle, non-root container spec, allowlisted CORS, request size cap,
input allowlists (no SQL string building), 401/200 shared-key auth with constant-time comparison,
no stack traces/DSNs in any response, `npm audit` 0.
Open: single shared API key with a single history namespace (HIGH), in-process rate limiting (MEDIUM),
no CSP/security headers at the app layer (MEDIUM), `pyarrow` advisory in the offline data path (MEDIUM).

## 15. Limitations (must be stated in any demo)

1. **No departure date or booking timestamp** in the data → no calendar/seasonality and **no future-date
   accuracy claim**.
2. Metrics come from a group-disjoint random split, **not** a chronological backtest.
3. Error is material: MAE ₹2,613.28, p90 absolute error ₹7,186.82, bias +₹297.78.
4. **Hyderabad–Bangalore Business** is a known weak route; Business intervals are wide (half-width
   ₹9,971.65) and slightly under-covered (78.39 % vs 80 %).
5. Outputs are **historical estimates**, never live airline prices or availability.
6. SHAP values are associational, not causal.
7. History is single-tenant (shared key), rate limiting is per process, and the container image is
   unverified in this environment.

## 16. Future enhancements

Live fare feed integration behind the same API contract; per-user auth and history ownership;
Redis rate limiting + multi-replica deployment; chronological retraining once dated data exists;
per-route models or hierarchical shrinkage for thin Business routes; drift monitoring and a model
registry; frontend codegen from OpenAPI to eliminate hand-written types.
