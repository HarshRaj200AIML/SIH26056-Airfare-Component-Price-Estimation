# Database migration report — Phase 12 to Phase 16

## 1. Revision chain

```
0001_create_prediction_history
  └─ 0002_create_intelligence_tables        (Phase 9: models + tables, no services)
       └─ 0003_phase12_16_integration      (this work)
```

`0003_phase12_16_integration` is **purely additive**. Nothing is renamed, dropped or narrowed, and
`prediction_history` is untouched.

## 2. What migration 0003 changes

### `fare_alerts` — new lifecycle/type columns (all nullable or server-defaulted)

| Column | Type | Null | Default |
| --- | --- | --- | --- |
| `name` | `String(64)` | yes | — |
| `alert_type` | `String(32)` | no | `predicted_fare_below` |
| `direction` | `String(8)` | no | `below` |
| `stops` | `SmallInteger` | no | `0` |
| `days_left` | `SmallInteger` | no | `15` |
| `threshold_fare` | `Numeric(12,2)` | yes | — |
| `tolerance_pct` | `Numeric(6,2)` | yes | — |
| `cooldown_minutes` | `Integer` | no | `360` |
| `channel` | `String(16)` | no | `in_app` |
| `consecutive_failures` | `Integer` | no | `0` |
| `last_notified_at` | `DateTime(timezone=True)` | yes | — |

Applied through `op.batch_alter_table(..., recreate="auto")`, which is what makes the same migration
work on SQLite (no `ADD COLUMN … NOT NULL` without a default) and on PostgreSQL.

New index: `ix_fare_alerts_alert_type`.

### `fare_alert_notifications` — new table

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer PK autoincrement | |
| `notification_id` | String(36) | unique index `ix_…_notification_id` |
| `alert_id` | String(36) | FK → `fare_alerts.alert_id`, `ON DELETE CASCADE` |
| `event_id` | Integer | FK → `fare_alert_events.id`, `ON DELETE SET NULL` |
| `owner_key` | String(64) | sha256 of the API key, or `local-single-tenant` |
| `channel` | String(16) | `in_app` \| `email` (check constraint) |
| `status` | String(12) | `sent` \| `skipped` \| `failed` (check constraint) |
| `dedup_key` | String(64) | **UNIQUE** — idempotent delivery |
| `title` / `body` / `detail` | String(160/512/255) | notification text, no secrets |
| `sent_at` | DateTime(tz) | set only when actually delivered |
| `created_at` | DateTime(tz) | `server_default now()` |

Constraints: `fk_fare_alert_notifications_alert`, `fk_fare_alert_notifications_event`,
`ux_fare_alert_notifications_dedup`, `ck_fare_alert_notifications_status`,
`ck_fare_alert_notifications_channel`.

Indexes: `ix_fare_alert_notifications_notification_id` (unique),
`ix_fare_alert_notifications_created_at`,
`ix_fare_alert_notifications_owner_created` (`owner_key`, `created_at`) for the inbox query.

`dedup_key` is both the uniqueness rule and the index used by the per-delivery lookup, so no extra index
was added.

## 3. Tables reused rather than recreated

`route_alternatives`, `budget_plans`, `fare_anomaly_events`, `eco_estimates`, `fare_alerts`,
`fare_alert_events` and `prediction_history` already existed from migrations 0001/0002 (Phase 9). The
Phase 12–15 services write into them; creating a parallel set would have split the intelligence schema
in two. This is an explicit decision, recorded here.

## 4. Verification performed

On a scratch SQLite database (never the project database):

1. `alembic upgrade head` → all three revisions applied cleanly.
2. The new columns and table are present; `fare_alert_notifications` enforces its constraints
   (an invalid `status` is rejected).
3. `alembic downgrade 0002_create_intelligence_tables` → notification table dropped, indexes dropped,
   added columns removed; pre-existing alert rows (which predate the columns) remained valid.
4. `alembic upgrade head` again → clean re-upgrade.

The test suite runs this same migration path via `run_migrations()` in `backend/tests/conftest.py`
before every app instance, so the migration is exercised dozens of times per run (244 passing tests).

Commands (as used, from the project root):

```bash
export PYTHONPATH="." ALEMBIC_DATABASE_URL="sqlite:///scratch.db"
./.venv/Scripts/python.exe -c "
from alembic import command; from alembic.config import Config
c = Config('backend/alembic.ini'); c.set_main_option('script_location','backend/alembic')
command.upgrade(c,'head'); command.downgrade(c,'0002_create_intelligence_tables'); command.upgrade(c,'head')
"
```

## 5. PostgreSQL status

Not verified on this machine: no PostgreSQL server is available, so the PostgreSQL-only tests are
skipped (10 skipped tests). The migration avoids dialect-specific SQL except inside
`batch_alter_table(recreate="auto")`, which is the documented Alembic route for both dialects, and all
column types used (`Numeric`, `SmallInteger`, `DateTime(timezone=True)`, `String`) are portable. This is
a **stated gap**, not a claim of PostgreSQL verification.

## 6. Timestamp consistency

Every new timestamp column is timezone-aware (`DateTime(timezone=True)`); the services normalise naive
values read back from SQLite with a UTC assumption at the boundary (`_aware()` helper in
`alert_service.py`) before comparing them with `datetime.now(timezone.utc)`. This fixed a real
naive-vs-aware comparison bug found during Phase 14 work.
