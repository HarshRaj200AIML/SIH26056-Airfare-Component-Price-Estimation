# Phase 9 — Database Design

Revision `0002_create_intelligence_tables` (revises `0001_create_prediction_history`).
Implemented in `backend/alembic/versions/0002_create_intelligence_tables.py` and mirrored in
`backend/app/database/models.py`. Verified up → down → up on SQLite and PostgreSQL 16.2.

Measured on the live PostgreSQL database after `alembic upgrade head`:

```
public tables: 10   (alembic_version + prediction_history + 8 new)
indexes:       37   (explicit + PK/unique)
foreign keys:   3
alembic:       0002_create_intelligence_tables
```

## 1. Design rules

1. **Additive only.** `prediction_history` is not altered, so Phase 4 code and every existing API
   response keep working against the same schema.
2. **No duplicated prediction data.** A scenario stores *inputs*; a result row stores *outputs* and
   references its parent by public id. Fares are never copied from `prediction_history`.
3. **Dialect neutrality.** `Numeric` for money/measurements, `SmallInteger` for bounded counts,
   `DateTime(timezone=True)` + `server_default=now()`, `String` ids. Checks are declared inline because
   SQLite only enforces CHECK at table creation — and the suite runs the real migration on both engines.
4. **Provenance columns are mandatory, not optional:** `model_version` on anything model-derived,
   `evidence`/`data_quality`/`method` on anything that could be mistaken for an observation.
5. **Every table has `created_at`** (db-assigned, tz-aware) and an index for the paginated read paths.

## 2. Tables (columns / indexes / check constraints)

| Table | Purpose | Cols | Idx | Checks |
|---|---|---|---|---|
| `fare_scenarios` | reusable what-if inputs (`origin_kind`: api/calendar/route/budget) | 13 | 4 | 4 |
| `fare_recommendations` | BOOK/WAIT/INSUFFICIENT_EVIDENCE result | 15 | 4 | 5 |
| `fare_alerts` | owner-scoped threshold alerts | 14 | 5 | 3 |
| `fare_alert_events` | evaluations, deduplicated per alert+slot | 11 | 4 | 2 |
| `route_alternatives` | ranked route candidates | 15 | 4 | 6 |
| `budget_plans` | constraint-based optimisation result | 13 | 3 | 3 |
| `fare_anomaly_events` | deviation scores with reference group + sufficiency | 19 | 4 | 6 |
| `eco_estimates` | emissions estimates with factor source/version | 15 | 4 | 5 |

### `fare_scenarios`
`scenario_id` (uuid, unique) · `origin_kind` · airline/route/duration/stops/days_left/cabin ·
`model_version` · `created_at` · `expires_at`.
Checks: `days_left >= 1`, `duration_hours > 0`, `0 <= stops <= 3`,
`origin_kind IN ('api','calendar','route','budget')`. Index `(source_city, destination_city)`.

### `fare_recommendations`
`request_id` (unique) · `scenario_id` → `fare_scenarios.scenario_id` (**ON DELETE SET NULL**) ·
`decision` · `confidence` · `evidence` · `estimated_fare`/bounds/`quoted_fare`/`potential_savings` ·
`risk_preference` · `rationale` · `model_version`.
Checks: decision set, confidence set, evidence set, `estimated_fare > 0`, `quoted_fare > 0 OR NULL`.

### `fare_alerts`
`alert_id` (uuid, unique) · **`owner_key`** (HMAC of the API key, never the key) · route · `airline?` ·
cabin · `max_estimated_fare` · `check_frequency` · `status` · `last_checked_at` · `expires_at` ·
`created_at` · `updated_at` (`onupdate=now()`).
Checks: threshold > 0, frequency set, status set. Index `(owner_key, status)` — every tenant read uses
it, which is what prevents cross-owner access.

### `fare_alert_events`
`alert_id` → `fare_alerts.alert_id` (**ON DELETE CASCADE**) · `dedup_key` · `triggered` ·
`estimated_fare`/bounds · `threshold_at_event` · `evidence` · `detail`.
`UNIQUE (alert_id, dedup_key)` — a duplicated scheduler run becomes a constraint violation instead of a
second notification. Index `(alert_id, created_at)` for event history pagination.

### `route_alternatives`
`request_id` (unique) · origin/destination/`via_city?` · `kind` · stops · `distance_km?` ·
`duration_hours?` · `estimated_fare`/bounds · `rank` · `data_quality`.
Checks: kind set, quality set, `0 <= stops <= 3`, `rank >= 1`, fare > 0, distance > 0 or NULL.
Index `(origin, destination, rank)`.

### `budget_plans`
`request_id` (unique) · route · `total_budget` · cabin · `max_stops` · `flexibility_days` ·
`route_request_id?` → `route_alternatives.request_id` (**SET NULL**) · `estimated_fare?` ·
`within_budget?` · `feasibility`.
Checks: feasibility set, budget > 0, fare > 0 or NULL. An infeasible plan is *storable* and labelled,
so it can be audited rather than silently discarded.

### `fare_anomaly_events`
`request_id` (unique) · the full input row · `observed_fare` · `expected_fare` · `residual_pct?` ·
`score` · `classification` · `method` · `reference_group` · `reference_size` · `data_sufficiency`.
Checks: classification set, method set, sufficiency set, fares > 0, `score >= 0`.
Index `(classification, created_at)`.

### `eco_estimates`
`request_id` (unique) · route · `distance_km` · cabin · `aircraft_type?` · `passengers` · stops ·
`emissions_kg_co2e` · `grams_per_passenger_km` · `factor_source` · `factor_version` · `data_quality`.
Checks: quality set, distance > 0, passengers > 0, stops range, emissions ≥ 0.

## 3. Relationship map

```
fare_scenarios 1──0..n fare_recommendations        (scenario_id, SET NULL)
fare_alerts    1──0..n fare_alert_events           (alert_id, CASCADE)
route_alternatives 1──0..n budget_plans            (route_request_id, SET NULL)
prediction_history        (independent: Phase 4 writes keep flowing)
fare_anomaly_events, eco_estimates  (independent result tables, no parents)
```

`SET NULL` on the two analytical links is deliberate: deleting a scenario/route must not destroy the
advice or plan that referenced it — the result stays auditable, the link simply becomes empty.
`CASCADE` on alert events is the opposite case: an event has no meaning without its alert, and orphan
rows would corrupt the dedup guarantee.

## 4. Retention and growth

| Table | Expected volume | Retention |
|---|---|---|
| `prediction_history` | unchanged | keep (existing behaviour) |
| `fare_scenarios` | ~1 row per advice/calendar/route request | `expires_at` + weekly purge (`< now - 90 days`) |
| `fare_recommendations`, `route_alternatives`, `budget_plans`, `fare_anomaly_events`, `eco_estimates` | 1 row per request | 180 days, then aggregate; no personal data involved |
| `fare_alerts` | small | until user deletes or `expires_at` |
| `fare_alert_events` | ≤ alerts × checks/day (bounded by frequency) | 90 days, cascades with the alert |

A purge task is *documented here and not implemented* — it belongs with the scheduler in Phase 14, and
this document is the contract for it.

## 5. Migration behaviour (tested)

| Test | Result |
|---|---|
| `upgrade head` creates all 8 tables, keeps `prediction_history` | ✅ |
| ORM metadata ↔ migrated schema parity (tables + columns, no drift) | ✅ |
| `downgrade 0001` drops the 8 tables, keeps `prediction_history`, sets `alembic_version=0001` | ✅ SQLite + PostgreSQL |
| re-`upgrade head` after downgrade | ✅ |
| PostgreSQL type check (`timestamp with time zone`, `numeric`, `boolean`) | ✅ |
| PostgreSQL constraint/index presence (`ck_fare_recommendations_decision`, `ux_fare_alert_events_alert_dedup`) | ✅ |
| Dedup enforced by the database, cascade delete verified | ✅ both engines |
| Ownership scoping query shape | ✅ |

Commands used:

```bash
ALEMBIC_DATABASE_URL=postgresql+psycopg2://…/airfare ./.venv/bin/python -m alembic -c backend/alembic.ini upgrade head
TEST_POSTGRES_URL=postgresql+psycopg2://…/airfare_test ./.venv/bin/pytest backend/tests/test_phase9_schema.py -q
./.venv/bin/python -m alembic -c backend/alembic.ini downgrade 0001_create_prediction_history   # rollback path
```

## 6. Known limitations

- No database-level row security: ownership is enforced by the query shape (`WHERE owner_key = …`),
  which the service layer must never forget. A future phase can add PostgreSQL RLS once real user
  identities exist.
- `owner_key` inherits the shared-key model's weakness: two people who share the API key share one
  alert namespace. Documented; fixing it requires accounts, not a schema change.
- No partitioning or archival job yet; volumes are tiny (bytes per row), so this is deferred
  deliberately rather than overlooked.
