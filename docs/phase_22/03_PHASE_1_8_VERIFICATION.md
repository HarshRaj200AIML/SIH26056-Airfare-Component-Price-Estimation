# Phase 22 — 03 Phase 1–8 Verification

Each phase was checked against its shipped documentation and, where executable, its running code and
evidence. No report was reconstructed and no missing original value was invented.

## Phase 1 — Research and planning

| Requirement | Evidence | Status |
|---|---|---|
| Project scope documentation | `docs/00-project-documentation.md` … `docs/14-phase1-checklist.md` | present |
| Problem statement | `docs/01-problem-analysis.md`, `docs/13-github-foundation.md` | present |
| Dataset provenance | `docs/dataset_acquisition.md`, `docs/dataset_licence_report.md`, `docs/SOURCES.md` (CC0-1.0 corpus) | present |
| Feature definitions | `docs/feature_engineering.md`, `docs/ml_strategy.md` | present |
| Documented limitations | `docs/05-dataset-feasibility.md`, `docs/booking_window_feasibility.md` | present |

## Phase 2 — Data processing

Verified from Phase 20’s dataset audit, which recomputed the same split from the persisted corpus
(`artifacts/phase_21/evidence/limitations.json`):

| Requirement | Value | Status |
|---|---|---|
| Rows / raw columns / model features | 300,153 / 12 / 20 | pass |
| Split | train 210,116 · validation 45,004 · test 45,033 | pass |
| Group separation | group-disjoint by `itinerary_group_id` | pass |
| Overlap (train/val, train/test, val/test) | 0 / 0 / 0 — no leakage | pass |
| Missing cells / duplicate rows | 0 / 0 | pass |
| Dataset fingerprint | `e0b9bf13…cacd35b` | recorded |

Preprocessing consistency is enforced at inference time by the saved pipeline
(`prep` + `model` steps both present) and the Phase 3 `feature_schema.json`; the Phase 22 live
prediction reproduced the canonical value exactly, which is an end-to-end check of the mapping.

## Phase 3 — Original ML model

| Check | Expected | Measured |
|---|---|---|
| SHA-256 | `da384bc6…bf6f4` | identical |
| Size | 8,153,468 bytes | identical |
| Canonical Economy prediction | ₹3,390.58 | ₹3,390.58 |
| Empirical interval | ₹1,519.43–₹5,261.73 | identical |
| Test MAE / RMSE / R² | 2,613.2787 / 4,739.3159 / 0.953121 | identical |
| Pipeline steps | `prep`, `model` | present |
| Version match | `phase3-v1.0.0` | `True` |
| Conformal half-widths | Business ₹9,971.65, Economy ₹1,871.15 | identical |

Evidence: `artifacts/phase_22/evidence/canonical_prediction.txt`, `model_integrity.json`,
`logs/test_model_loading_after_fix.log`. No retraining or replacement occurred.

## Phase 4 — FastAPI backend

Health (`/health`, `/ready`), prediction (`/predict`, `/predict/explain`), validation and error
envelopes verified live. Auth: API-key gating is present for history/bulk explanation and, in
production, is mandatory at startup. API documentation exposure is environment-gated: production
hides `/docs`, `/redoc` and `/openapi.json` unless `EXPOSE_API_DOCS=true` (verified with real
`Settings`).

## Phase 5 — React frontend

The application serves from `http://127.0.0.1:5175`; all 15 pages are lazy routes behind `AppShell`.
Sidebar navigation, prediction form, responsive layout, loading and error states are covered by the
82 Vitest tests and Playwright tests 1–20. Screenshots:
`artifacts/phase_22/evidence/predict_page_desktop.png`, `model_evaluation_desktop.png`.

## Phase 6 — Initial integration

Live end-to-end prediction through the UI proxy returned ₹3,390.58 with the interval, `model`
metadata, resolved inputs and disclaimer. Invalid inputs return 422 with field details that the UI
renders without clearing the form (frontend test suite). Error envelopes are consistent between
`/predict`, `/model-info` and the evaluation endpoints.

## Phase 7–8 — Deployment preparation

**Configuration and documentation only — no deployment was performed and none is claimed.**

Verified: `deploy/` contains production compose/env templates; `.env.local.example` and
`deploy/.env.production.example` are consistent with the current `Settings` fields (the older
`.env.example` is explicitly marked historical in the file itself); `frontend/nginx.conf` and
`backend/Dockerfile`/`docker-entrypoint.sh` exist; the production guards (API key required, docs
hidden, proxy trust validated) behave as documented.

**Not verified:** running the containers, TLS, Caddy, reverse proxy, or PostgreSQL in any deployment
topology. Those remain infrastructure limitations (report 17).
