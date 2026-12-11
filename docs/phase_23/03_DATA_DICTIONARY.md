# 03 — Data Dictionary

## 3.1 `fare_observations`

One row = one *observed* fare from a named provider at a known moment. Never a prediction, never a
live quotation.

| Column | Type | Null | Meaning |
|---|---|---|---|
| `id` | Integer PK | no | Surrogate key. |
| `observation_id` | String(36) unique, indexed | no | Public uuid4 identifier. |
| `source_provider` | String(32) | no | Who supplied the record (`csv_upload`, `xlsx_upload`, `authorized_api`, or a value from the file). |
| `source_reference` | String(128) | yes | The provider's own id for this offer/record (≤128 chars, no control characters). |
| `origin` | String(64) | no | Departure city, canonical catalogue spelling when known. |
| `destination` | String(64) | no | Arrival city. |
| `airline` | String(64) | no | Carrier, canonical catalogue spelling when known. |
| `cabin_class` | String(16) | no | `Economy` or `Business` (the system's universe). |
| `observed_fare` | Numeric(12,2) | no | The fare as observed, > 0. |
| `currency` | String(3) | no | ISO-4217 code; the DB checks length 3, the engine checks membership. |
| `observation_timestamp_utc` | DateTime(tz), indexed | no | **When the provider saw this fare.** |
| `collection_timestamp_utc` | DateTime(tz) | no | **When this system ingested it** (defaults to ingestion time). |
| `departure_datetime_utc` | DateTime(tz), indexed | yes | **Scheduled departure**, when the provider states it. |
| `booking_datetime_utc` | DateTime(tz) | yes | **When a booking actually happened**, when known. Usually NULL. |
| `stops` | SmallInteger | yes | 0–3, when supplied. |
| `flight_duration_hours` | Numeric(5,2) | yes | Scheduled duration, > 0. A minutes column is converted and the conversion is recorded. |
| `data_quality_status` | String(16) | no | `accepted` or `warning` (rejected rows are never stored). |
| `provenance_metadata` | JSON | yes | file/provider context: `filename`, `provider_label`, `file_format`, `source_row`, `column_mapping`, `conversions`, `job_id`. |
| `ingestion_job_id` | String(36), indexed | yes | The job that stored this row. |
| `dedup_fingerprint` | String(64) unique | no | SHA-256 of provider, route, airline, cabin, fare, currency, observation time, departure time, reference. |
| `created_at` | DateTime(tz), indexed | no | Database-assigned insert time. |

### Timestamp semantics (enforced, not just documented)

| Field | Question it answers | Is it ever interchangeable with the others? |
|---|---|---|
| `observation_timestamp_utc` | When was this fare seen? | No |
| `collection_timestamp_utc` | When did we receive it? | No |
| `booking_datetime_utc` | When was a ticket bought? | No |
| `departure_datetime_utc` | When does the flight leave? | No |

Rules: `departure > observation`; `booking ≥ observation`; `booking < departure`; an observation more
than `INGESTION_FUTURE_TOLERANCE_HOURS` (default 1) in the future is rejected; `collection <
observation` is a warning. A timestamp without a timezone is **recorded as UTC with a
`TIMESTAMP_ASSUMED_UTC` warning** — never silently shifted to local time.

## 3.2 `ingestion_jobs`

| Column | Type | Meaning |
|---|---|---|
| `job_id` | String(36) unique | Public id used by the API. |
| `owner_key` | String(64), indexed | HMAC-derived scope; every read filters on it. |
| `provider` / `provider_kind` | String | `csv_upload` \| `xlsx_upload` \| `authorized_api`. |
| `status` | String(32) | `preview`, `completed`, `completed_with_rejections`, `failed`. |
| `filename`, `file_format`, `size_bytes` | — | What was uploaded (basename only). |
| `total_rows`, `blank_rows` | Integer | File shape. |
| `accepted_rows`, `warning_rows`, `rejected_rows`, `duplicate_rows` | Integer | Mutually exclusive outcome counts. |
| `inserted_rows` | Integer | Rows actually committed (0 for a preview). |
| `attempt_count` | Integer | Which attempt succeeded (bounded retry is visible). |
| `error_message` | String(512) | Safe reason for a failed import; never a driver message. |
| `created_at`, `completed_at` | DateTime(tz) | Audit times. |

Invariant: `accepted + warning + rejected + duplicate = total_rows`.

## 3.3 `ingestion_row_issues`

| Column | Type | Meaning |
|---|---|---|
| `job_id` | FK → `ingestion_jobs.job_id` | Owning job (CASCADE on delete). |
| `row_number` | Integer ≥ 1 | Data-row index in the file. |
| `source_row` | Integer | Physical file row (`row_number + 1`, header is row 1). |
| `severity` | String(8) | `rejected` \| `warning`. |
| `code` | String(48) | Stable machine code (`INVALID_CURRENCY`, `DUPLICATE_OBSERVATION`, …). |
| `field` | String(48) nullable | Which field caused it. |
| `message` | String(512) | Human-readable, safe to display. |

The raw fare is **not** copied into the issue table; the report carries codes, fields and messages.

## 3.4 Canonical ingestion field names

`source_provider`, `source_reference`, `origin`, `destination`, `airline`, `cabin_class`,
`observed_fare`, `currency`, `observation_timestamp_utc`, `collection_timestamp_utc`,
`departure_datetime_utc`, `booking_datetime_utc`, `stops`, `flight_duration_hours`.

Required: `origin`, `destination`, `airline`, `cabin_class`, `observed_fare`, `currency`,
`observation_timestamp_utc`. Everything else is optional and recorded as NULL rather than invented.

## 3.5 Accepted header aliases (abridged)

| Canonical | Aliases |
|---|---|
| `origin` | origin, source_city, from_city, from, departure_city |
| `destination` | destination, destination_city, to_city, to, arrival_city |
| `airline` | airline, carrier, airline_name, flight_airline |
| `cabin_class` | cabin_class, cabin, class, cabin_type, fare_class |
| `observed_fare` | observed_fare, fare, price, total_fare, amount, fare_inr, observed_price |
| `currency` | currency, currency_code, fare_currency |
| `observation_timestamp_utc` | …, observed_at, seen_at, quoted_at, timestamp |
| `collection_timestamp_utc` | …, collected_at, ingested_at |
| `departure_datetime_utc` | …, departure_date, departure, departure_time |
| `booking_datetime_utc` | …, booking_date, booked_at, purchase_date |
| `stops` | stops, stop, number_of_stops, num_stops, total_stops |
| `flight_duration_hours` | …, duration, duration_hours, duration_minutes |

A `duration_minutes` header triggers a documented minutes→hours conversion recorded in
`mapping.conversions` and in each row's `provenance_metadata`.
