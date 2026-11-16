# 12 — Phase-wise Development Roadmap

Phase 1 is complete when this document's gate is signed off (`14-phase1-checklist.md`). No Phase 2 work
starts before then. Durations are working estimates for a small team, not commitments.

## Phase 1 — Foundation (current, documentation only)

**Deliverables:** problem analysis, market research, FR/NFR specs, dataset feasibility, ML strategy,
architecture (Mermaid), DB design, API contract, security & ethics, risk register, documentation pack,
repo foundation, Phase 2 prerequisites.
**Exit gate:** checklist signed; data source decision recorded; out-of-scope list agreed.
**Explicit non-deliverable:** no model, no code.

## Phase 2 — Data & Modelling (core technical phase)

| Week | Work | Output | Gate |
|---|---|---|---|
| 1 | Acquire corpus, hash, record licence/provenance; build canonical schema loader; EDA (row counts, dupes, missingness, fare distribution, `days_left` coverage) | `data/raw` + `PROVENANCE.md`, `notebooks/01-eda.ipynb`, data quality report | Dataset licence + `days_left` presence confirmed (R-01/R-02 gates) |
| 1–2 | Repo scaffold for code (`ml/`, `backend/`, `frontend/`, `infra/`), CI skeleton, pre-commit, Docker Compose base | Green CI on an empty app | `docker compose up` works |
| 2 | Feature builder (shared train/serve module), chronological split with group assertion, leakage tests | `ml/features.py`, split artefacts, leakage test suite | Split assertion + feature allowlist tests pass |
| 3 | Baselines (a)–(d); Ridge/Lasso; RandomForest/ExtraTrees | Baseline metrics table | Baselines reproducible from a clean run |
| 3–4 | XGBoost / LightGBM / CatBoost + time-series CV + bounded hyperparameter search | Comparison table, CV reports | All candidates evaluated on identical splits |
| 4 | Ablations E5–E9 (`days_left`, raw vs log target, random vs chronological CV, cold start, SHAP stability) | Ablation report | E5 answered with numbers |
| 5 | Model card, feature importance artefacts, interval calibration, model registry entry | `models/<version>/`, model card | Coverage measured and published |
| 5 | Model comparison report + metrics JSON checked in | `reports/model-comparison.md` | Selection rule from 06 §6.10 applied in writing |

**Phase 2 exit criteria:** a registered model artefact with reproducible metrics, a model card, and a
documented answer to "how much does the booking window matter?".

## Phase 3 — Application (API + UI + persistence)

| Week | Work | Gate |
|---|---|---|
| 6 | FastAPI skeleton, config, error envelope, health endpoints, Alembic migrations from the Phase 1 schema | `/healthz`, `/readyz` green in container |
| 6–7 | Search + prediction endpoints, feature builder wired to serving, model registry loader | Prediction endpoint matches offline predictions on a fixed fixture set |
| 7 | Analytics, history, preferences, alerts, feedback endpoints | Contract tests against `09-api-specification.md` |
| 8 | React estimator UI (form → prediction card → comparison → trend chart → explanation panel) | A first-time user reaches an estimate in ≤ 3 interactions |
| 8 | Auth integration, rate limiting, secret handling, security test plan execution | Authorization matrix + injection probes pass |
| 9 | Load test, latency report, accessibility pass, error-state UI | NFR-001/002/013 measured and reported with real numbers |

## Phase 4 — Hardening, Deployment, Submission

| Week | Work | Gate |
|---|---|---|
| 10 | Docker images, compose/prod config, TLS ingress, backups, restore rehearsal | Clean-clone deploy in ≤ 10 min |
| 10 | Monitoring: structured logs, metrics dashboard, uptime probe | Dashboard shows p95 + error rate |
| 11 | Optional: self-collected observation polling through a licensed API (within ToS) to demonstrate a live data path | Terms respected; polling volume within quota |
| 11 | Documentation finalisation: model card, API docs, demo script, SIH presentation, README refresh | Docs match the running system |
| 12 | Buffer, bug fixing, presentation rehearsal, submission | Dry-run demo without notes |

## Optional / stretch (only after the core is solid)

- Conformal prediction intervals with guaranteed marginal coverage.
- Round-trip and multi-city support (needs data the corpus does not have).
- Airport-level granularity + nearby-airport suggestions.
- A/B comparison of two model versions behind a flag.
- Batch CSV prediction endpoint for analysts.
- MLflow for experiment tracking (if experiment count justifies it).

## Milestones (GitHub)

| Milestone | Contains | Definition of done |
|---|---|---|
| `M1-foundation` | All Phase 1 docs | Checklist signed |
| `M2-data` | Ingestion, EDA, schema loader | Provenance + quality report merged |
| `M3-models` | Baselines → GBDTs, ablations | Comparison report + model card merged |
| `M4-api` | All endpoints + contract tests | OpenAPI snapshot matches docs |
| `M5-ui` | Estimator, comparison, trends, history | Usable demo end to end |
| `M6-release` | Docker, deploy, monitoring, demo script | Hosted URL + tagged release `v1.0.0` |

## What "done" means for the SIH submission

A judge can: open the app, enter a route/date/airline, get a fare with an interval and the top drivers;
see the model's measured MAE/RMSE/R² against named baselines; read the model card that states exactly
where the model is unreliable; and run `docker compose up` from the repo to reproduce it. Anything less
is an incomplete submission; anything more is optional.
