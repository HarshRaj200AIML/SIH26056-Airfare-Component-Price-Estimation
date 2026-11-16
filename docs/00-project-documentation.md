# 00 — Project Documentation Pack (Task 11)

This is the consolidated submission document. Each section is authoritative in its own numbered file;
this pack is the version to hand to evaluators.

---

## 1. Project Abstract

Airfares for the same seat change continuously, and a passenger searching today has no reliable
reference for whether a quoted fare is reasonable, nor how much of it is explained by the route,
carrier, schedule or how far in advance the ticket is being bought. **Airfare Price Estimation**
(SIH 2026, problem statement SIH26056) addresses this as a supervised regression problem: estimate the
fare for a given origin–destination pair, airline, travel date, journey duration and booking window
(`days_left`), then explain the estimate.

The project delivers a reproducible machine-learning pipeline — ingestion, validation, feature
construction, categorical encoding, chronological splitting, multi-model comparison, evaluation with
MAE / RMSE / R² (plus MAPE, MdAPE, 90th-percentile error and prediction-interval coverage), and
feature-importance analysis — alongside a FastAPI service, a PostgreSQL schema, and an interactive React
estimator. Model quality is reported against explicit naive baselines (route median; route × cabin ×
booking-window median), not in isolation, and every prediction carries an interval and a
confidence flag rather than a bare number.

The distinguishing contribution is **transparency rather than a claim of superior accuracy**: the data
provenance, split methodology, metrics, ablations (notably the value of the booking-window feature) and
known limitations are published with the model card, so the system's behaviour can be audited and
reproduced. No live booking, inventory or ticketing capability is claimed or built.

*Phase 1 status: foundation complete, no model or application code written (deliberate).*

## 2. Problem Statement Analysis

See `01-problem-analysis.md`. In brief: the technical problem is a leakage-prone temporal regression
over tabular travel data; the business problem is decision support under price uncertainty; the user
problem is fare opacity, timing anxiety, and the inability to compare airlines on like-for-like
conditions. Regression is chosen because the target is continuous and the user-facing quantity is a
currency error. Deep learning is rejected as unjustified for tabular data at this scale.

## 3. Project Objectives

**Primary.** A reproducible regression pipeline estimating airfare from route, airline, travel date,
duration and booking window, evaluated with MAE, RMSE and R² on a chronologically held-out test set, and
served through an interactive estimator.

**Secondary.** (i) compare ≥ 6 model families under one protocol; (ii) quantify the booking-window
feature by ablation; (iii) ship feature importance in the product; (iv) provide prediction intervals;
(v) deliver a documented REST API and normalized database; (vi) maintain auditable data provenance.

**Non-objectives.** No booking/ticketing, no live inventory, no personalised pricing, no accuracy
claims beyond measured test-set error.

## 4. Scope of Work

**In scope.** Domestic Indian routes present in the training corpus; economy and business cabins where
data supports them; single-direction fares; point + interval prediction; airline comparison; fare-trend
analytics from stored observations; prediction history; feature-importance explanation; batch
prediction; model card and metrics report.

**Out of scope.** International/multi-city/round-trip logic; ancillaries pricing; live availability;
payments; mobile apps; price alerts against live inventory (alerts are confined to stored data and
labelled as such).

## 5. Software Requirements Specification (digest)

Full text: `03-functional-requirements.md` (FR-001 … FR-018) and
`04-non-functional-requirements.md` (NFR-001 … NFR-028).

**Functional (abridged).**

| ID | Requirement | Priority |
|---|---|---|
| FR-001 | Capture search inputs (origin, destination, date, cabin, airline) | Must |
| FR-002 | Resolve source/destination to canonical airports with autocomplete | Must |
| FR-003 | Airline selection restricted to carriers on the route | Should |
| FR-004 | Travel-date selection with past/horizon validation | Must |
| FR-005 | Journey duration derived from schedule or user-supplied, plausibility-bounded | Should |
| FR-006 | Booking-window (`days_left`) computed server-side and auditable | Must |
| FR-007 | Fare prediction with interval, confidence, model version | Must |
| FR-008 | Airline comparison for fixed conditions | Should |
| FR-009 | Paginated, owner-scoped prediction history | Should |
| FR-010 | Fare trend visualisation with small-sample suppression | Should |
| FR-011 | Per-prediction feature contributions (≤ 5) + global importance | Should |
| FR-012 | Aggregated field-level input validation | Must |
| FR-013 | Stable error codes, `request_id`, no internal leakage, 503 on model failure | Must |
| FR-014 | Expose active model and its metrics (transparency) | Could |
| FR-015 | Price alerts over stored data, labelled by evaluation source | Could |
| FR-016 | User preferences (currency, cabin, home airport) | Could |
| FR-017 | Route analytics aggregates with `n` and suppression | Should |
| FR-018 | Prediction outcome feedback for error monitoring | Could |

**Non-functional (abridged).** p95 prediction latency ≤ 300 ms at 20 rps on a 1 vCPU/2 GB container
(NFR-001); comparison p95 ≤ 800 ms; ≥ 50 rps throughput; readiness ≤ 15 s; 99.0% demo availability;
zero PII columns; TLS 1.2+; per-IP and per-token rate limits; ≥ 80% backend coverage; byte-identical
metrics on a clean rerun; WCAG 2.1 AA on interactive controls; `docker compose up` from a clean clone
in ≤ 10 min. **All targets are unverified until measured** — no benchmark has been run in Phase 1.

## 6. Feasibility Study

Full text: `05-dataset-feasibility.md`.

| Dimension | Finding |
|---|---|
| **Technical** | Feasible. Tabular regression with ~300k rows runs on a laptop; the stack (FastAPI, scikit-learn, XGBoost, PostgreSQL, React) is mature and free |
| **Data** | Feasible *conditionally*: the public Kaggle corpus (300,261 rows, 6 airlines, 6 Indian metros, 11 Feb – 31 Mar 2022, includes `days_left` and `price`) is the only readily available corpus carrying a genuine booking-window feature. It has no booking timestamp, no airports, binned times, and one market/one period |
| **Live data** | Not feasible for free at scale: Amadeus self-service gives cached test data under a monthly quota and omits LCCs and three major carriers; Duffel is a booking API with no fare archive; BTS DB1B/DB1C is US-domestic and has no booking date; Travelpayouts caches 2–7 days. Live augmentation is possible only as small, ToS-compliant polling |
| **Economic** | Feasible: zero licence cost for the research corpus; hosting on a free/cheap tier; no paid APIs required for the core deliverable |
| **Operational** | Feasible: single VM, two containers plus DB, nightly backups |
| **Legal/ethical** | Flagged: the corpus is scraped and its redistribution terms must be recorded; we do not redistribute restricted raw data and do not scrape sources that forbid it |
| **Schedule** | Feasible in ~12 weeks with the phase plan in `12-roadmap.md` |

**Conditional risk:** if a corpus with booking-window data cannot be secured, scope must be formally
reduced (documented kill criterion in `11-risk-assessment.md`), not silently worked around.

## 7. Technology Stack Justification

| Layer | Choice | Why | Rejected alternative |
|---|---|---|---|
| Language (ML/API) | Python 3.11+ | Ecosystem dominance for tabular ML; single language for pipeline and service | R (weaker serving story), Julia (immature ecosystem) |
| Data | pandas + NumPy | Standard, sufficient at 300k rows | Polars (faster but unnecessary here; revisit at 10M rows) |
| ML | scikit-learn (pipelines, encoders, linear/RF/ET/HGB, metrics) | Consistent API, leakage-safe `Pipeline`, reproducible | Hand-rolled training loops |
| Boosting | XGBoost, LightGBM, CatBoost | Best-known accuracy on tabular data; native categorical handling; comparable under one protocol | Deep nets (no evidence of gain here) |
| Explainability | SHAP + permutation importance | Model-agnostic, per-prediction attribution (FR-011) | Coefficients only (linear-only); LIME (less stable) |
| Validation/API | FastAPI + Pydantic v2 | Validation is a deliverable; generates OpenAPI so docs cannot drift; async | Flask (manual validation), Django REST (heavier) |
| DB | PostgreSQL 16 | FK integrity for history/alerts, JSONB for explanations, strong indexing, free | MongoDB (no relational integrity), SQLite (concurrency) |
| Frontend | React + Vite + Tailwind + Recharts | Fast iteration, small bundle, declarative charts; TypeScript for API contracts | Plotly (heavier), Angular (steeper) |
| Serving | Uvicorn, stateless containers | Horizontal scale with no code change | In-process model in the frontend (unacceptable: leaks artefacts) |
| Packaging | Docker + Compose | One-command reproducibility for judges (NFR-026) | Kubernetes (over-engineering at this scale) |
| CI/CD | GitHub Actions | Free, native to the repo, secret scanning | Jenkins (operational overhead) |
| Experiment tracking | Files + metrics JSON + registry table (MLflow optional later) | Sufficient for the experiment count; no server to run | MLflow server (premature) |

## 8. System Architecture (digest)

Full diagrams: `07-architecture.md`.

- **Client:** React SPA (search form, prediction card, comparison table, trend chart, explanation panel,
  history, alerts).
- **Edge:** TLS-terminating ingress with rate limiting and static asset serving.
- **Application:** stateless FastAPI; routers → services → repositories; Pydantic validation; JWT auth;
  model loaded from an immutable registry at startup; SHAP explanation service.
- **Data:** PostgreSQL (users, airports, airlines, routes, searches, predictions, history, preferences,
  alerts, observations, model registry) plus an object store for raw data and reports.
- **Offline:** training pipeline (ingest → validate → features → chronological split → train → evaluate →
  register); scheduled jobs for ToS-compliant polling, alert evaluation and feedback metrics.
- **Key property:** one `build_features` module shared by training and serving; the request path never
  trains; model promotion is a registry pointer change.

## 9. Database Design (digest)

Full text and DDL: `08-database-design.md`. Twelve tables in 3NF for identity/dimension data, with two
deliberate denormalisations (`prediction_history.summary` as a presentation snapshot;
`fare_predictions.explanation` as JSONB). Integrity via FKs, interval-ordering checks, a natural unique
key on observations (blocks duplicate ingestion), and a partial unique index guaranteeing exactly one
active model version. No PII columns: identity is an opaque `auth_subject`. Indexes are justified per
query pattern; partitioning is documented as a scaling path but deliberately not implemented.

## 10. API Specification (digest)

Full contract: `09-api-specification.md`. Fourteen endpoints under `/api/v1`: airport/airline lookup,
search capture, prediction, airline comparison, fare trend, route summary, history (list/delete), active
model metadata, preferences (get/put), alerts (CRUD), prediction feedback, and operational health
endpoints. A single error envelope with stable codes; cursor pagination; idempotency keys on prediction;
rate-limit headers. Design only — nothing implemented in Phase 1.

## 11. Risk Assessment (digest)

Full register: `11-risk-assessment.md`. Highest-scored risks: missing booking-window data (R-01),
corpus licensing (R-02), temporal generalisation failure (R-03), metric leakage (R-04), scope creep
(R-05), metric misrepresentation (R-07), cold-start nonsense (R-09), and the "how are you better than
Hopper?" evaluation risk (R-15). Kill criteria are defined in advance so the project cannot quietly
degrade into unverifiable claims.

## 12. Phase-wise Roadmap (digest)

Full plan: `12-roadmap.md`. Phase 1 foundation (done) → Phase 2 data & modelling (5 weeks, gates on
provenance and split integrity) → Phase 3 application (4 weeks, gates on contract tests and measured
latency) → Phase 4 hardening, deployment, submission (3 weeks). Optional stretch work is listed
separately and is explicitly not part of the committed scope.

## 13. Declaration of Accuracy

Every external capability statement in this pack is traceable in `SOURCES.md`. No dataset statistic,
model metric, latency number or accuracy claim in this pack has been measured by us yet, and the
documents say so where relevant. Where a vendor claim is quoted (e.g. a 95% accuracy figure), it is
labelled a vendor claim and is not treated as evidence.
