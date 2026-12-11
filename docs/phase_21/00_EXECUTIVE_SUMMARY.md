# Phase 21 — Executive Summary

**Project:** SIH26056 — Airfare Component: Price Estimation  
**Phase:** 21 — Advanced Machine Learning Model Evaluation Dashboard  
**Date:** 2026-11-28  
**Status:** **PHASE 21 — COMPLETE.** All 17 acceptance criteria pass; one known pre-existing backend test failure and eight pre-existing dependency advisories are preserved and reported, not hidden.

## What was delivered

A read-only, interactive evaluation dashboard at **`/model-evaluation`** backed by nine read-only API endpoints under **`/api/v1/model-evaluation`**. It presents the recorded Phase 20 evidence for the active Original Random Forest and four experimental candidates, explains the pre-registered selection guards, and compares route, airline, cabin and residual behaviour.

The dashboard never retrains a model, never loads a candidate artifact merely to display metrics, never replaces the active model, and never exposes a filesystem path, model path or secret. The active model remains the Original Random Forest.

## Headline recorded results

| Model | Test MAE | Test RMSE | Test R² | Status |
|---|---:|---:|---:|---|
| **Original Random Forest** | **₹2,613.28** | **₹4,739.32** | **0.953121** | **Active / approved** |
| HistGradientBoosting | ₹2,581.32 | ₹4,566.78 | 0.956472 | Experimental, not approved |
| Extra Trees | ₹2,681.27 | ₹4,832.05 | 0.951268 | Experimental, not approved |
| Tuned Random Forest | ₹2,690.29 | ₹4,828.06 | 0.951349 | Experimental, not approved |
| Gradient Boosting | ₹2,758.93 | ₹4,853.00 | 0.950845 | Experimental, not approved |

HistGradientBoosting has the best **aggregate test** MAE/RMSE/R², but Phase 20 did not approve it: validation MAE improved by only 0.0044%, median absolute percentage error and P90 absolute error are worse than the active model, mean bias is +₹368.45 versus +₹297.78, Economy MAE is 4.69% worse, nonstop MAE is 51.6% worse, and the candidate failed the pre-registered selection guards. The dashboard shows those regressions directly.

Route analysis: 30 recorded routes, HistGradientBoosting better on 15 and worse on 15. The documented Hyderabad–Bangalore weakness remains; the active model has test MAE ₹10,503.19 there versus ₹9,136.10 for HGB, and both over-predict heavily. Airline analysis: 2 of 6 airlines improve under HGB and 4 worsen. Cabin analysis: Business improves by ₹240.11 while Economy worsens by ₹56.45.

Residual analysis uses the recorded aggregate percentiles, price-decile errors and the documented Hyderabad–Bangalore Business rows. A per-row residual histogram and actual-vs-predicted chart are explicitly marked unavailable: Phase 20 did not persist raw residual rows, and this phase does not fabricate them.

## Verification summary

| Check | Result |
|---|---|
| Phase 21 backend tests | **21 passed**, exit 0 |
| Full backend suite | 384 passed, 10 skipped, **1 known pre-existing failure**, exit 1 |
| Frontend tests | **82 passed** (13 files), exit 0 |
| TypeScript typecheck | exit 0 |
| Production build | exit 0; dashboard chunk 55.81 kB / 13.78 kB gzip |
| Playwright E2E | **20 passed**, exit 0 |
| Phase 18 focused backend | 37 passed |
| Phase 19 focused backend | 35 passed |
| Phase 20 focused backend | 17 passed |
| Phase 20 artifact integrity | 11/11 checks passed, exit 0 |
| Bandit | 0 findings, exit 0 |
| pip-audit | 8 pre-existing advisory entries, exit 1 |
| npm audit (production) | 0 vulnerabilities, exit 0 |

## Important limitations

- PostgreSQL, Redis, Docker and Caddy were not started or tested; the local backend uses SQLite and those dependencies remain unverified.
- The full backend suite retains the known Phase 20 failure in `backend/tests/test_model_loading.py::test_model_info_has_no_paths_or_secrets`: the legacy report files `reports/phase3/bias_by_cabin.csv` and `reports/phase3/error_by_route.csv` are absent, so the legacy model card returns no known weaknesses. Phase 21 does not modify Phase 3 reports or weaken that test.
- Per-row residual charts are unavailable because the source evidence contains aggregates only.
- The evaluation is one group-disjoint holdout split of a single 2022 corpus with no calendar dates; it is not a production forecast guarantee.
- Backup deviation: restoration snapshots of every modified existing file are under `artifacts/phase_21/backups/20261128_phase21/final/`, but the pre-edit copy step was missed before the first edits. The snapshots are post-edit restoration copies, not pre-change originals. This is a process deviation, not a functional acceptance failure.

## Evidence

All logs, JSON evidence, screenshots and the API benchmark are under `artifacts/phase_21/`. A detailed command/exit-code record is in `artifacts/phase_21/logs/status.txt`. Reports `01`–`18` document the audit, traceability, API, analysis sections, tests, security, performance and handover.
