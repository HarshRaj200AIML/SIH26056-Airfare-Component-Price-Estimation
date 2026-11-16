# 14 — Phase 1 Completion Checklist & Phase 2 Readiness

## A. Phase 1 deliverables — status

| # | Deliverable | File | Status |
|---|---|---|---|
| 1 | Problem statement analysis (technical + business, users, objectives, scope, challenges) | `01-problem-analysis.md` | ✅ Complete |
| 2 | Competitor/market research with verified-vs-assumed tagging | `02-market-research.md` | ✅ Complete |
| 3 | Functional requirements FR-001…FR-018 with acceptance criteria | `03-functional-requirements.md` | ✅ Complete |
| 4 | Non-functional requirements NFR-001…NFR-028 with test methods | `04-non-functional-requirements.md` | ✅ Complete |
| 5 | Dataset feasibility, canonical schema, missing-data and leakage risks | `05-dataset-feasibility.md` | ✅ Complete |
| 6 | ML strategy (models, encoding, preprocessing, splits, CV, metrics, selection) | `06-ml-strategy.md` | ✅ Complete |
| 7 | Architecture with 6 Mermaid diagrams | `07-architecture.md` | ✅ Complete |
| 8 | Normalized PostgreSQL design with DDL, indexes, rationale | `08-database-design.md` | ✅ Complete |
| 9 | REST API contract with schemas, validation, error codes | `09-api-specification.md` | ✅ Complete |
| 10 | Security and ethical analysis | `10-security-and-ethics.md` | ✅ Complete |
| 11 | Risk register with kill criteria | `11-risk-assessment.md` | ✅ Complete |
| 12 | Phase-wise roadmap and milestones | `12-roadmap.md` | ✅ Complete |
| 13 | GitHub foundation (repo, structure, branching, env strategy) | `13-github-foundation.md` | ✅ Complete |
| 14 | Consolidated documentation pack (abstract, SRS digest, feasibility, stack justification) | `00-project-documentation.md` | ✅ Complete |
| 15 | Source register for every external claim | `SOURCES.md` | ✅ Complete |
| 16 | Environment configuration contract | `.env.example` | ✅ Complete |

**Not produced in Phase 1, by design:** model code, dataset download, API implementation, UI, Docker
images, benchmark numbers. Their absence is the point of a foundation phase, not an omission.

## B. Decisions that must be recorded before Phase 2 (owner: project lead)

| # | Decision | Current recommendation | Recorded? |
|---|---|---|---|
| D1 | Primary training corpus | Kaggle "Flight Price Prediction" (300,261 rows, Feb–Mar 2022, EaseMyTrip, includes `days_left`) | ☐ record licence text + SHA-256 |
| D2 | Secondary/ablation corpus | 10,683-row Kaggle flight-fare set (no booking window) | ☐ |
| D3 | Live augmentation (optional) | Amadeus self-service within free test quota **or** Travelpayouts daily polling, ToS-compliant | ☐ |
| D4 | Target currency and tax basis | INR, taxes included, one adult, one direction | ☐ |
| D5 | Scope cut if D1 unavailable | Reduce to route/airline/date estimation; declare booking-window requirement partially met | ☐ |
| D6 | Auth provider | Any OIDC provider with JWKS; anonymous mode for public endpoints | ☐ |
| D7 | Hosting target | Single small VM with Docker Compose | ☐ |

## C. Phase 1 approval sign-off

| Check | Criterion | Sign-off |
|---|---|---|
| C1 | Official SIH problem statement (route, airline, travel date, duration, booking window; regression; encoding; model comparison; MAE/RMSE/R²; feature importance; interactive estimator) is covered by an FR | ☐ Project lead |
| C2 | Every FR maps to an objective (traceability table in doc 03) | ☐ Project lead |
| C3 | Every NFR has a measurable target and a stated test method, and none is presented as achieved | ☐ QA lead |
| C4 | No fabricated dataset statistic, API capability or model metric anywhere in `docs/` | ☐ Reviewer |
| C5 | Dataset licensing and provenance procedure agreed (doc 05 §5.7) | ☐ Project lead |
| C6 | Leakage-prevention protocol agreed (doc 06 §6.8) and reflected in the split design | ☐ ML lead |
| C7 | Out-of-scope list agreed and frozen; changes require a written change note | ☐ Whole team |
| C8 | Unresolved assumptions listed (doc 01 §1.11) and each has an owner | ☐ Project lead |
| C9 | Kill criteria accepted (doc 11) — the team agrees to report negative results honestly | ☐ Whole team |
| C10 | Architecture reviewed: stateless API, single feature-builder module, registry-based model promotion | ☐ Backend + ML leads |

## D. Prerequisites to begin Phase 2 (blocking)

1. **Data secured and licensed.** Primary corpus downloaded, hashed, licence recorded in
   `data/PROVENANCE.md`; `days_left` (or an equivalent capture-time-derived booking window) confirmed
   present. *If this fails, decision D5 is taken before any code is written.*
2. **Environment ready.** Python 3.11+ environment with a lockfile; Docker available; repository scaffold
   for `ml/`, `backend/`, `frontend/` created with CI passing on an empty app.
3. **Evaluation protocol frozen.** Split dates, baselines (a)–(d), metric definitions, selection rule and
   the pre-registered experiment list (E1–E9) written down before the first model is trained.
4. **Schema frozen.** Canonical dataset schema fixed (doc 05 §5.3) so ingestion and training agree.
5. **Naming/versioning convention fixed.** Model version format, artefact layout, metrics JSON keys.
6. **Team roles assigned.** Data lead, ML lead, backend lead, frontend lead, reviewer.
7. **Repository hygiene in place.** `.gitignore` for data/models/env, pre-commit hooks, secret scanner.

## E. Phase 2 readiness assessment

| Dimension | Readiness | Comment |
|---|---|---|
| Problem understanding | **High** | Fully specified, scoped, with explicit non-goals |
| Requirements | **High** | 18 FRs + 28 NFRs with acceptance criteria and test methods |
| Data | **Medium** | One viable corpus identified; licence and provenance not yet recorded; no booking timestamp |
| Modelling plan | **High** | Protocol, encodings, splits, CV, metrics, ablations pre-registered |
| Architecture | **High** | Diagrams + component responsibilities + shared feature module |
| Database | **High** | DDL, constraints, indexes, privacy posture |
| API | **High** | Full contract; implementation pending |
| Security | **Medium-High** | Controls specified; tests pending implementation |
| Evaluation credibility | **High** | Baselines and kill criteria defined before results exist |
| Deployment | **Medium** | Plan defined; nothing containerised yet |

**Overall: READY for Phase 2, conditional on prerequisite D-1 (licensed data with a booking-window
signal).** That single dependency is the real gate — everything else is well specified.

## F. What Phase 2 will be judged on

1. A reproducible training run from a clean clone with recorded data version and seed.
2. A metrics table including all baselines, with n, date ranges and split dates.
3. The booking-window ablation answered with numbers.
4. A model card that states where the model is wrong.
5. Green leakage tests (group-disjoint split assertion, feature allowlist, fold-safe encoders).
