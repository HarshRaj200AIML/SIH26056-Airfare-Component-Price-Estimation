# Phase 9 — Report

Date: 2026-11-17 · Base commit: `ad96f7b` (Phase 8 complete) · Scope: architecture + data foundation only.

## Decision

**PASS.** The extension architecture is defined, the database foundation is implemented and verified
on SQLite and PostgreSQL, and every pre-existing test still passes. No endpoint, service or UI was
added — Phase 10 starts from a green, compatible base.

## What was actually done

| # | Task | Evidence |
|---|---|---|
| 1 | Audited existing modules | `architecture_design.md` §1 maps the real files (routes, services, middleware, migrations) |
| 2 | Designed service boundaries | 8 services with explicit read/write ownership and a "one prediction path" rule (§2) |
| 3 | Designed API contracts | `data_contracts.md`: 12 endpoints, request/response shapes, validation catalogue, idempotency |
| 4 | Designed database migrations | revision `0002`, 8 tables, 37 indexes, 10 check-constraint groups, 3 FKs |
| 5 | Defined data provenance | 5 mandatory facts (`source`, `timestamp`, `observed`, `confidence`, `limitations`) in every contract and table |
| 6 | Defined feature availability | explicit matrix: no departure date, no booking timestamp, no live feed — and what that forbids |
| 7 | Defined uncertainty conventions | conformal interval ≠ decision confidence; no invented probabilities; `insufficient_evidence` is a first-class answer |
| 8 | Defined authorization and limits | shared key + `owner_key` scoping, 404-not-403, per-route rate budgets, scheduler token |
| 9 | Defined scheduled-task architecture | single advisory-locked evaluator invoked externally, idempotent by unique `(alert_id, dedup_key)` |
| 10 | Prepared backward-compatibility tests | full suite + a migration test that proves the change is additive |

## Implemented in code

| File | Change |
|---|---|
| `backend/app/database/models.py` | +8 ORM models (`FareScenario`, `FareRecommendation`, `FareAlert`, `FareAlertEvent`, `RouteAlternative`, `BudgetPlan`, `FareAnomalyEvent`, `EcoEstimate`), `TimestampMixin`; `PredictionRecord` untouched |
| `backend/alembic/versions/0002_create_intelligence_tables.py` | new revision with a complete `downgrade()` |
| `backend/tests/test_phase9_schema.py` | 12 tests: migration, downgrade, ORM parity, checks, dedup, cascade, ownership, types, numeric precision, PostgreSQL round-trip |
| `backend/tests/test_database.py` | revision assertion now compares to the Alembic **head** instead of a literal (adding a migration can no longer fake a failure) |
| `backend/tests/test_postgres_integration.py` | same correction |

## Test results

| Suite | Before Phase 9 | After Phase 9 |
|---|---|---|
| Backend (`backend/tests`) | 118 passed | **130 passed** (118 + 12 new) |
| Phase 2/3 regression (`tests`) | 69 passed | **69 passed** |
| Ruff | clean | clean |
| PostgreSQL migration round-trip | — | **upgrade → 0001 → upgrade, all green** |

Live verification on the application database:

```
10 tables · 37 indexes · 3 foreign keys · alembic_version = 0002_create_intelligence_tables
prediction_history still present and serving (prediction + explanation suites: 22 passed)
```

## Backward compatibility

| Contract | Status |
|---|---|
| `POST /api/v1/predict`, `/predict/explain` | unchanged, tests green |
| `GET /api/v1/predictions`, `/{id}` | unchanged, schema unchanged |
| `/health`, `/ready`, catalogs, `/model-info` | unchanged |
| Existing migrations | untouched; `0002` only adds |
| Existing frontend | no change required; no route moved |
| Docker/Caddy/CI | untouched (no new service needs a new port or secret) |

The Phase 9 migration is additive, which is why a rollback to `0001` is a safe operation: it drops only
the eight new tables.

## Deliberate non-decisions (deferred, with the phase that owns them)

| Item | Deferred to | Reason |
|---|---|---|
| Any scheduler process/daemon | Phase 14 | must not start before alert semantics and dedup exist |
| Isolation Forest anomaly model | Phase 13 | needs reference groups large enough to train; the gate is defined now |
| Aircraft/operational emissions data | Phase 15 | no source exists; `data_quality='approximate'` is the honest label |
| Per-user accounts | Out of scope | a shared API key is not an identity; documented rather than faked |
| Retention/purge job | Phase 14 | needs the scheduler it piggybacks on |

## Risks carried into Phase 10

1. **Calendar honesty is the easiest place to break trust** — the schema and the contract both carry
   `axis: "days_left"` and `date_effects_available: false` so a UI cannot silently become a weekday
   calendar.
2. **Buy/wait must not become forecasting.** The only defensible comparison is quoted fare vs model
   estimate + interval; anything else needs timestamped data that does not exist.
3. **Alert namespaces are shared** under one API key; per-owner scoping limits the damage but does not
   create real isolation.
4. **Eight services over one model process:** each new endpoint adds latency pressure to a CPU-bound
   predictor (93 % of one core at 50 concurrent users). Calendar and route endpoints must batch
   predictions and stay capped, as specified in `architecture_design.md` §9.

## Next step

Phase 10 (Buy Now vs Wait Advisor) — implementation begins only after this report is reviewed, per the
brief's gate. The gate condition is met: existing tests pass, the API is compatible, and the migration
upgrades *and* downgrades cleanly.
