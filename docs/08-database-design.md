# 08 — Database Design (Task 8)

PostgreSQL 16. Design goals: referential integrity for history/alerts, no sensitive PII, JSONB only
where the payload is genuinely variable (explanation vectors), and indexes justified by the actual
query patterns in `09-api-specification.md`.

## 8.1 Entity–relationship diagram

```mermaid
erDiagram
    users ||--o{ flight_searches : "makes"
    users ||--o| user_preferences : "has"
    users ||--o{ price_alerts : "owns"
    airports ||--o{ routes : "origin"
    airports ||--o{ routes : "destination"
    airlines ||--o{ routes : "operates"
    routes ||--o{ flight_searches : "searched_as"
    airlines ||--o{ flight_searches : "requested_carrier"
    flight_searches ||--o{ fare_predictions : "produces"
    fare_predictions ||--o{ prediction_history : "logged_as"
    fare_predictions ||--o| prediction_feedback : "receives"
    routes ||--o{ price_alerts : "watches"
    airlines ||--o{ price_alerts : "filters"
    routes ||--o{ fare_observations : "observed_on"
    airlines ||--o{ fare_observations : "observed_for"
    model_registry ||--o{ fare_predictions : "scored_by"
```

## 8.2 Tables

### 8.2.1 `users`
Deliberately minimal: identity is an opaque subject from the auth provider summary only.

| Column | Type | Constraints |
|---|---|---|
| `id` | `uuid` | PK, `DEFAULT gen_random_uuid()` |
| `auth_subject` | `text` | `NOT NULL`, `UNIQUE` — opaque ID from the auth provider |
| `display_name` | `text` | `NULL`, `CHECK (char_length(display_name) <= 80)` |
| `locale` | `text` | `NOT NULL DEFAULT 'en-IN'` |
| `created_at` | `timestamptz` | `NOT NULL DEFAULT now()` |
| `last_seen_at` | `timestamptz` | `NULL` |
| `deleted_at` | `timestamptz` | `NULL` (soft delete; hard purge job removes rows) |

**No** email, phone, address, passport, payment data, or IP address is stored. If an auth provider
supplies an email, it is **not** persisted.

### 8.2.2 `airports`

| Column | Type | Constraints |
|---|---|---|
| `iata_code` | `char(3)` | **PK**, `CHECK (iata_code ~ '^[A-Z]{3}$')` |
| `icao_code` | `char(4)` | `UNIQUE`, nullable |
| `name` | `text` | `NOT NULL` |
| `city` | `text` | `NOT NULL` |
| `city_code` | `char(3)` | `NOT NULL` (city-level code, e.g. `DEL`) |
| `country_code` | `char(2)` | `NOT NULL` |
| `timezone` | `text` | `NOT NULL` (IANA name) |
| `latitude` | `numeric(9,6)` | `NOT NULL`, `CHECK (latitude BETWEEN -90 AND 90)` |
| `longitude` | `numeric(9,6)` | `NOT NULL`, `CHECK (longitude BETWEEN -180 AND 180)` |

### 8.2.3 `airlines`

| Column | Type | Constraints |
|---|---|---|
| `code` | `varchar(3)` | **PK** (IATA where available, else internal) |
| `icao_code` | `char(4)` | nullable |
| `name` | `text` | `NOT NULL`, `UNIQUE` |
| `is_low_cost` | `boolean` | `NOT NULL DEFAULT false` (curated, provenance recorded) |
| `is_active` | `boolean` | `NOT NULL DEFAULT true` |

### 8.2.4 `routes`

| Column | Type | Constraints |
|---|---|---|
| `id` | `bigserial` | **PK** |
| `origin_iata` | `char(3)` | `NOT NULL`, FK → `airports(iata_code)` |
| `destination_iata` | `char(3)` | `NOT NULL`, FK → `airports(iata_code)` |
| `distance_km` | `numeric(7,1)` | `NOT NULL`, `CHECK (distance_km > 0)` |
| `is_domestic` | `boolean` | `NOT NULL DEFAULT true` |
| — | — | `UNIQUE (origin_iata, destination_iata)`, `CHECK (origin_iata <> destination_iata)` |

### 8.2.5 `flight_searches` (one row per user request)

| Column | Type | Constraints |
|---|---|---|
| `id` | `uuid` | **PK** |
| `user_id` | `uuid` | `NULL` (anonymous allowed), FK → `users(id)` `ON DELETE CASCADE` |
| `route_id` | `bigint` | `NOT NULL`, FK → `routes(id)` |
| `airline_code` | `varchar(3)` | `NULL`, FK → `airlines(code)` (null = all carriers) |
| `cabin_class` | `text` | `NOT NULL`, `CHECK (cabin_class IN ('economy','business','first'))` |
| `departure_date` | `date` | `NOT NULL` |
| `booking_reference_date` | `date` | `NOT NULL`, `CHECK (booking_reference_date <= departure_date)` |
| `days_left` | `smallint` | `NOT NULL`, `CHECK (days_left >= 0)` — computed server-side |
| `duration_minutes` | `integer` | `NULL`, `CHECK (duration_minutes IS NULL OR duration_minutes > 0)` |
| `duration_source` | `text` | `NOT NULL DEFAULT 'schedule'`, `CHECK (duration_source IN ('schedule','user'))` |
| `client_kind` | `text` | `NOT NULL DEFAULT 'web'`, `CHECK (client_kind IN ('web','api','batch'))` |
| `request_id` | `uuid` | `NOT NULL` (correlates with logs) |
| `created_at` | `timestamptz` | `NOT NULL DEFAULT now()` |

### 8.2.6 `model_registry`

| Column | Type | Constraints |
|---|---|---|
| `version` | `text` | **PK** (e.g. `xgb-2026-11-01-1`) |
| `algorithm` | `text` | `NOT NULL` |
| `artifact_path` | `text` | `NOT NULL` |
| `feature_list` | `jsonb` | `NOT NULL` (ordered array of feature names) |
| `metrics` | `jsonb` | `NOT NULL` (mae, rmse, r2, mape, mdape, p90, coverage, n, split dates) |
| `train_period` | `daterange` | `NOT NULL` |
| `data_version` | `text` | `NOT NULL` |
| `known_limitations` | `jsonb` | `NOT NULL` (non-empty array) |
| `is_active` | `boolean` | `NOT NULL DEFAULT false` |
| `created_at` | `timestamptz` | `NOT NULL DEFAULT now()` |

Partial unique index enforces **at most one active model**:
`CREATE UNIQUE INDEX ux_model_one_active ON model_registry (is_active) WHERE is_active;`

### 8.2.7 `fare_predictions`

| Column | Type | Constraints |
|---|---|---|
| `id` | `uuid` | **PK** |
| `search_id` | `uuid` | `NOT NULL`, FK → `flight_searches(id)` `ON DELETE CASCADE` |
| `model_version` | `text` | `NOT NULL`, FK → `model_registry(version)` |
| `airline_code` | `varchar(3)` | `NOT NULL`, FK → `airlines(code)` |
| `predicted_fare` | `numeric(10,2)` | `NOT NULL`, `CHECK (predicted_fare > 0)` |
| `interval_lower` | `numeric(10,2)` | `NOT NULL`, `CHECK (interval_lower > 0)` |
| `interval_upper` | `numeric(10,2)` | `NOT NULL` |
| `currency` | `char(3)` | `NOT NULL DEFAULT 'INR'` |
| `confidence` | `text` | `NOT NULL`, `CHECK (confidence IN ('high','medium','low'))` |
| `extrapolation_risk` | `boolean` | `NOT NULL DEFAULT false` |
| `explanation` | `jsonb` | `NULL` (top-k signed contributions + base value) |
| `latency_ms` | `integer` | `NULL`, `CHECK (latency_ms >= 0)` |
| `created_at` | `timestamptz` | `NOT NULL DEFAULT now()` |
| — | — | `CHECK (interval_lower <= predicted_fare AND predicted_fare <= interval_upper)` |

### 8.2.8 `prediction_history`

Append-only, per-user read model. Why it exists separately from `fare_predictions`: history is a
user-scoped, denormalised timeline (search inputs + result in one row) so the UI list query is a
single index scan instead of a 3-way join; predictions remain the model-side record and are never
mutated by history operations.

| Column | Type | Constraints |
|---|---|---|
| `id` | `bigserial` | **PK** |
| `user_id` | `uuid` | `NOT NULL`, FK → `users(id)` `ON DELETE CASCADE` |
| `search_id` | `uuid` | `NOT NULL`, FK → `flight_searches(id)` `ON DELETE CASCADE` |
| `prediction_id` | `uuid` | `NOT NULL`, FK → `fare_predictions(id)` `ON DELETE CASCADE`, `UNIQUE` |
| `summary` | `jsonb` | `NOT NULL` (route, airline, date, fare, currency — presentation snapshot) |
| `created_at` | `timestamptz` | `NOT NULL DEFAULT now()` |

`UNIQUE (prediction_id)` prevents duplicated history entries on retries.

### 8.2.9 `user_preferences`

| Column | Type | Constraints |
|---|---|---|
| `user_id` | `uuid` | **PK**, FK → `users(id)` `ON DELETE CASCADE` |
| `default_currency` | `char(3)` | `NOT NULL DEFAULT 'INR'` |
| `default_cabin` | `text` | `NOT NULL DEFAULT 'economy'`, `CHECK (default_cabin IN ('economy','business','first'))` |
| `home_airport` | `char(3)` | `NULL`, FK → `airports(iata_code)` |
| `preferred_airlines` | `varchar(3)[]` | `NOT NULL DEFAULT '{}'` |
| `explanation_verbosity` | `text` | `NOT NULL DEFAULT 'compact'`, `CHECK (... IN ('compact','detailed'))` |
| `updated_at` | `timestamptz` | `NOT NULL DEFAULT now()` |

### 8.2.10 `price_alerts`

| Column | Type | Constraints |
|---|---|---|
| `id` | `uuid` | **PK** |
| `user_id` | `uuid` | `NOT NULL`, FK → `users(id)` `ON DELETE CASCADE` |
| `route_id` | `bigint` | `NOT NULL`, FK → `routes(id)` |
| `airline_code` | `varchar(3)` | `NULL`, FK → `airlines(code)` |
| `cabin_class` | `text` | `NOT NULL DEFAULT 'economy'` |
| `departure_from` | `date` | `NOT NULL` |
| `departure_to` | `date` | `NOT NULL`, `CHECK (departure_to >= departure_from)` |
| `threshold_amount` | `numeric(10,2)` | `NOT NULL`, `CHECK (threshold_amount > 0)` |
| `currency` | `char(3)` | `NOT NULL DEFAULT 'INR'` |
| `is_active` | `boolean` | `NOT NULL DEFAULT true` |
| `last_triggered_at` | `timestamptz` | `NULL` |
| `created_at` | `timestamptz` | `NOT NULL DEFAULT now()` |

### 8.2.11 `fare_observations` (training + analytics source of truth)

| Column | Type | Constraints |
|---|---|---|
| `id` | `bigserial` | **PK** |
| `route_id` | `bigint` | `NOT NULL`, FK → `routes(id)` |
| `airline_code` | `varchar(3)` | `NOT NULL`, FK → `airlines(code)` |
| `cabin_class` | `text` | `NOT NULL` |
| `departure_date` | `date` | `NOT NULL` |
| `departure_slot` | `text` | `NOT NULL` |
| `arrival_slot` | `text` | `NOT NULL` |
| `duration_minutes` | `integer` | `NOT NULL`, `CHECK (duration_minutes > 0)` |
| `stops` | `smallint` | `NOT NULL`, `CHECK (stops BETWEEN 0 AND 3)` |
| `days_left` | `smallint` | `NOT NULL`, `CHECK (days_left >= 0)` |
| `fare_price` | `numeric(10,2)` | `NOT NULL`, `CHECK (fare_price > 0)` |
| `currency` | `char(3)` | `NOT NULL` |
| `captured_at` | `timestamptz` | `NULL` (null when the source has no capture time) |
| `source_name` | `text` | `NOT NULL` |
| `data_version` | `text` | `NOT NULL` |
| `is_synthetic` | `boolean` | `NOT NULL DEFAULT false` |
| `ingested_at` | `timestamptz` | `NOT NULL DEFAULT now()` |
| — | — | `UNIQUE (route_id, airline_code, cabin_class, departure_date, departure_slot, stops, days_left, source_name)` — natural key blocks duplicate ingestion |

### 8.2.12 `prediction_feedback`

| Column | Type | Constraints |
|---|---|---|
| `id` | `bigserial` | **PK** |
| `prediction_id` | `uuid` | `NOT NULL`, `UNIQUE`, FK → `fare_predictions(id)` `ON DELETE CASCADE` |
| `observed_fare` | `numeric(10,2)` | `NOT NULL`, `CHECK (observed_fare > 0)` |
| `observed_at` | `timestamptz` | `NOT NULL DEFAULT now()` |
| `note` | `text` | `NULL`, `CHECK (char_length(note) <= 500)` |

Immutable: `UPDATE`/`DELETE` revoked for the application role (corrections are new rows in a later
phase if needed).

## 8.3 Indexing decisions

| Index | Table / columns | Query it serves | Rationale |
|---|---|---|---|
| `ix_search_user_created` | `flight_searches (user_id, created_at DESC)` | history list | Covers the paginated, user-scoped, newest-first scan |
| `ix_search_route_date` | `flight_searches (route_id, departure_date)` | analytics, duplicate detection | Range scans per route |
| `ix_pred_search` | `fare_predictions (search_id)` | join for history/compare | FK join speed |
| `ix_pred_created` | `fare_predictions (created_at DESC)` | monitoring, feedback metrics | Recent-window aggregates |
| `ix_hist_user_created` | `prediction_history (user_id, created_at DESC)` | history endpoint | Single index scan, no sort |
| `ix_obs_route_days` | `fare_observations (route_id, days_left)` | trend chart (x = days_left) | The primary chart query |
| `ix_obs_route_depdate` | `fare_observations (route_id, departure_date)` | date-based analytics | Range filters |
| `ix_obs_airline` | `fare_observations (airline_code)` | airline aggregates | Grouping |
| `ix_alert_active` | `price_alerts (is_active, departure_from)` **partial** `WHERE is_active` | scheduler scan | Avoids scanning inactive alerts |
| `ix_alert_user` | `price_alerts (user_id)` | user's alert list | — |
| `ux_model_one_active` | `model_registry (is_active)` partial unique | registry lookup | Guarantees exactly one servable model |

No index on `fare_observations.currency` (single-currency corpus) and none on `explanation` (JSONB is
write-once, read by primary key).

## 8.4 Normalisation rationale

- **3NF for identity/dimension data** (`airports`, `airlines`, `routes`): codes repeat across millions
  of observation rows; storing strings there would inflate the table and make renames painful.
- **Controlled denormalisation** in `prediction_history.summary` (JSONB): the history UI needs a stable
  snapshot of what the user saw, which is semantically *not* the current state of `airports`/`routes`.
  Storing a snapshot is the correct choice, not a violation — it preserves the historical record.
- **`explanation` as JSONB** in `fare_predictions`: variable-length, model-version-specific, never
  queried by key. Normalising it into a `prediction_feature_contributions` table would add millions of
  narrow rows for no query benefit. If contribution analytics become a requirement, that table is the
  documented migration path.
- **`route_id` rather than string city pairs** everywhere except the search request echo.

## 8.5 Privacy posture (schema level)

Columns that must never be added: `email`, `phone`, `passport_number`, `payment_*`, `ip_address`,
`date_of_birth`, `precise_location`. `auth_subject` is opaque and one-way from our perspective. History
deletion is a real `DELETE` (cascade removes predictions? **no** — predictions are retained for model
monitoring but history rows and searches are removed; the schema handles this by making
`fare_predictions.search_id` `ON DELETE CASCADE`, so a deletion request must be executed as "delete
user's history rows, then anonymise searches" — documented in `10-security-and-ethics.md` §10.6).

## 8.6 Reference DDL (design artefact, not a runnable migration)

```sql
CREATE TABLE airlines (
  code            varchar(3) PRIMARY KEY,
  icao_code       char(4) UNIQUE,
  name            text NOT NULL UNIQUE,
  is_low_cost     boolean NOT NULL DEFAULT false,
  is_active       boolean NOT NULL DEFAULT true
);

CREATE TABLE airports (
  iata_code    char(3) PRIMARY KEY CHECK (iata_code ~ '^[A-Z]{3}$'),
  icao_code    char(4) UNIQUE,
  name         text NOT NULL,
  city         text NOT NULL,
  city_code    char(3) NOT NULL,
  country_code char(2) NOT NULL,
  timezone     text NOT NULL,
  latitude     numeric(9,6) NOT NULL CHECK (latitude BETWEEN -90 AND 90),
  longitude    numeric(9,6) NOT NULL CHECK (longitude BETWEEN -180 AND 180)
);

CREATE TABLE routes (
  id               bigserial PRIMARY KEY,
  origin_iata      char(3) NOT NULL REFERENCES airports(iata_code),
  destination_iata char(3) NOT NULL REFERENCES airports(iata_code),
  distance_km      numeric(7,1) NOT NULL CHECK (distance_km > 0),
  is_domestic      boolean NOT NULL DEFAULT true,
  CONSTRAINT ux_route UNIQUE (origin_iata, destination_iata),
  CONSTRAINT ck_route_distinct CHECK (origin_iata <> destination_iata)
);

CREATE TABLE model_registry (
  version           text PRIMARY KEY,
  algorithm         text NOT NULL,
  artifact_path     text NOT NULL,
  feature_list      jsonb NOT NULL,
  metrics           jsonb NOT NULL,
  train_period      daterange NOT NULL,
  data_version      text NOT NULL,
  known_limitations jsonb NOT NULL,
  is_active         boolean NOT NULL DEFAULT false,
  created_at        timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT ck_limitations_nonempty CHECK (jsonb_array_length(known_limitations) > 0)
);
CREATE UNIQUE INDEX ux_model_one_active ON model_registry (is_active) WHERE is_active;

CREATE TABLE flight_searches (
  id                     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id                uuid REFERENCES users(id) ON DELETE CASCADE,
  route_id               bigint NOT NULL REFERENCES routes(id),
  airline_code           varchar(3) REFERENCES airlines(code),
  cabin_class            text NOT NULL CHECK (cabin_class IN ('economy','business','first')),
  departure_date         date NOT NULL,
  booking_reference_date date NOT NULL,
  days_left              smallint NOT NULL CHECK (days_left >= 0),
  duration_minutes       integer CHECK (duration_minutes IS NULL OR duration_minutes > 0),
  duration_source        text NOT NULL DEFAULT 'schedule'
                          CHECK (duration_source IN ('schedule','user')),
  client_kind            text NOT NULL DEFAULT 'web' CHECK (client_kind IN ('web','api','batch')),
  request_id             uuid NOT NULL,
  created_at             timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT ck_booking_before_departure CHECK (booking_reference_date <= departure_date)
);
CREATE INDEX ix_search_user_created ON flight_searches (user_id, created_at DESC);
CREATE INDEX ix_search_route_date  ON flight_searches (route_id, departure_date);

CREATE TABLE fare_predictions (
  id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  search_id           uuid NOT NULL REFERENCES flight_searches(id) ON DELETE CASCADE,
  model_version       text NOT NULL REFERENCES model_registry(version),
  airline_code        varchar(3) NOT NULL REFERENCES airlines(code),
  predicted_fare      numeric(10,2) NOT NULL CHECK (predicted_fare > 0),
  interval_lower      numeric(10,2) NOT NULL CHECK (interval_lower > 0),
  interval_upper      numeric(10,2) NOT NULL,
  currency            char(3) NOT NULL DEFAULT 'INR',
  confidence          text NOT NULL CHECK (confidence IN ('high','medium','low')),
  extrapolation_risk  boolean NOT NULL DEFAULT false,
  explanation         jsonb,
  latency_ms          integer CHECK (latency_ms >= 0),
  created_at          timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT ck_interval_order
    CHECK (interval_lower <= predicted_fare AND predicted_fare <= interval_upper)
);
CREATE INDEX ix_pred_search  ON fare_predictions (search_id);
CREATE INDEX ix_pred_created ON fare_predictions (created_at DESC);

CREATE TABLE prediction_history (
  id            bigserial PRIMARY KEY,
  user_id       uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  search_id     uuid NOT NULL REFERENCES flight_searches(id) ON DELETE CASCADE,
  prediction_id uuid NOT NULL UNIQUE REFERENCES fare_predictions(id) ON DELETE CASCADE,
  summary       jsonb NOT NULL,
  created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_hist_user_created ON prediction_history (user_id, created_at DESC);

CREATE TABLE fare_observations (
  id               bigserial PRIMARY KEY,
  route_id         bigint NOT NULL REFERENCES routes(id),
  airline_code     varchar(3) NOT NULL REFERENCES airlines(code),
  cabin_class      text NOT NULL,
  departure_date   date NOT NULL,
  departure_slot   text NOT NULL,
  arrival_slot     text NOT NULL,
  duration_minutes integer NOT NULL CHECK (duration_minutes > 0),
  stops            smallint NOT NULL CHECK (stops BETWEEN 0 AND 3),
  days_left        smallint NOT NULL CHECK (days_left >= 0),
  fare_price       numeric(10,2) NOT NULL CHECK (fare_price > 0),
  currency         char(3) NOT NULL,
  captured_at      timestamptz,
  source_name      text NOT NULL,
  data_version     text NOT NULL,
  is_synthetic     boolean NOT NULL DEFAULT false,
  ingested_at      timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT ux_obs_natural UNIQUE
    (route_id, airline_code, cabin_class, departure_date, departure_slot,
     stops, days_left, source_name)
);
CREATE INDEX ix_obs_route_days    ON fare_observations (route_id, days_left);
CREATE INDEX ix_obs_route_depdate ON fare_observations (route_id, departure_date);
CREATE INDEX ix_obs_airline       ON fare_observations (airline_code);

CREATE TABLE price_alerts (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id         uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  route_id        bigint NOT NULL REFERENCES routes(id),
  airline_code    varchar(3) REFERENCES airlines(code),
  cabin_class     text NOT NULL DEFAULT 'economy',
  departure_from  date NOT NULL,
  departure_to    date NOT NULL,
  threshold_amount numeric(10,2) NOT NULL CHECK (threshold_amount > 0),
  currency        char(3) NOT NULL DEFAULT 'INR',
  is_active       boolean NOT NULL DEFAULT true,
  last_triggered_at timestamptz,
  created_at      timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT ck_alert_range CHECK (departure_to >= departure_from)
);
CREATE INDEX ix_alert_active ON price_alerts (is_active, departure_from) WHERE is_active;
CREATE INDEX ix_alert_user   ON price_alerts (user_id);

CREATE TABLE prediction_feedback (
  id            bigserial PRIMARY KEY,
  prediction_id uuid NOT NULL UNIQUE REFERENCES fare_predictions(id) ON DELETE CASCADE,
  observed_fare numeric(10,2) NOT NULL CHECK (observed_fare > 0),
  observed_at   timestamptz NOT NULL DEFAULT now(),
  note          text CHECK (char_length(note) <= 500)
);
```

## 8.7 Scaling notes (documented, not pre-built)

At 10× the current data, `fare_observations` is the only table that grows fast. The planned path is
native declarative partitioning by `departure_date` (monthly), with the existing indexes mirrored per
partition. No partitioning in Phase 2 — it would complicate the demo for no benefit at 300k rows.
