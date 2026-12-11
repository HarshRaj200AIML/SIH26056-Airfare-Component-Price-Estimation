# 06 — Data Quality Engine

Implemented in `backend/app/services/ingestion/quality.py` (rules) and
`backend/app/services/ingestion/normalization.py` (conversion). Every rule below is applied to every
row; **all** triggered rules are reported, not just the first.

## 6.1 Rejected vs warning

| Class | Meaning | Stored? |
|---|---|---|
| `rejected` | The row cannot be stored honestly. | No — reported with its file row number. |
| `duplicate` | The same observation already exists (or appears twice in the file). | No — counted separately. |
| `warning` | The row is storable but carries a caveat. | Yes, with `data_quality_status = 'warning'`. |
| `accepted` | No rule fired. | Yes, with `data_quality_status = 'accepted'`. |

Outliers are **always** warnings. Nothing is deleted, and no row is dropped for being unusual.

## 6.2 Rule catalogue

| Code | Severity | Rule | Rationale |
|---|---|---|---|
| `MISSING_REQUIRED_FIELD` | rejected | One of origin, destination, airline, cabin_class, observed_fare, currency, observation timestamp is empty. | A partial observation is not an observation. |
| `MISSING_COLUMN` / `SCHEMA_MISMATCH` | rejected (whole file) | A required *column* is absent. | Every row would fail; fail once, clearly, before writing anything. |
| `INVALID_NUMBER` | rejected | `observed_fare` (or a numeric field) is not a finite number — includes `=1+1`, `NaN`, `inf`. | Prevents spreadsheet formulas and non-numeric text entering a money column. |
| `INVALID_CURRENCY` | rejected | Not a 3-letter alphabetic code, or not in the supported ISO-4217 set. | Aggregating across an unknown currency would be wrong. |
| `NON_POSITIVE_FARE` | rejected | `observed_fare <= 0`. | Fares are positive; zero/negative is a parse or upstream defect. |
| `INVALID_TIMESTAMP` | rejected | A supplied timestamp cannot be parsed (ISO-8601, epoch seconds/millis and several documented layouts accepted). | Silently substituting a date would fabricate a fact. |
| `TIMESTAMP_ASSUMED_UTC` | warning | A timestamp had no offset and was recorded as UTC. | Documented convention; flagged so a reviewer sees it. |
| `FUTURE_OBSERVATION` | rejected | Observation time > now + `INGESTION_FUTURE_TOLERANCE_HOURS` (1 h). | A fare cannot have been observed in the future. |
| `IMPOSSIBLE_ORDERING` | rejected | `departure ≤ observation`; `booking < observation`; `booking ≥ departure`. | These are the four distinct facts the schema exists to keep apart. |
| `COLLECTION_BEFORE_OBSERVATION` | warning | Ingested before the fare was seen. | Possible clock skew; worth a flag, not a discard. |
| `DUPLICATE_OBSERVATION` | rejected | Fingerprint already in the database or earlier in the same file. | Re-imports must not double-count. |
| `IMPOSSIBLE_ROUTE` | rejected | origin == destination. | Not a valid itinerary. |
| `UNSUPPORTED_ROUTE_VALUES` | warning | City not in the model's catalogue. | Valid observation, outside model coverage. |
| `UNSUPPORTED_AIRLINE` | warning | Carrier not in the model's catalogue. | Same: keep the fact, flag the coverage gap. |
| `INVALID_CABIN` | rejected | Cabin is not `Economy`/`Business`. | The system's cabin universe; anything else cannot be interpreted. |
| `OUTLIER_FARE` | warning | (a) INR fare > ₹300,000, or (b) modified z-score `0.6745·(x−median)/MAD` beyond 3.5 within the batch's route+cabin group with ≥ 30 rows. | Flags for review; never deletes. Skipped when MAD = 0 (no dispersion evidence). |
| `SUSPICIOUS_PROVIDER_RECORD` | warning | Same provider reference with a different fare in one file; duration > 18 h; stops > 3; departure > 400 days after observation. | Internal contradictions worth a human look. |
| `INVALID_STOPS` | warning | Stop count not recognised (value left NULL). | Optional field: unreadable ≠ fatal. |
| `INVALID_DURATION` | warning | Duration ≤ 0 or unparseable (value kept/NULL, never guessed). | Optional field. |
| `INVALID_TEXT` | rejected | `source_reference` longer than 128 chars or containing control characters. | Bounds and integrity of the provenance field. |

## 6.3 Distribution-based checks use the batch, then the database

Outlier detection needs a distribution; the engine builds route+cabin groups from the file being
imported. With fewer than `INGESTION_OUTLIER_MIN_GROUP` rows the check is **skipped** and the row is
not flagged — absence of evidence is not evidence. Duplicate detection, by contrast, consults the
database, so it works even for a single-row file.

## 6.4 Which checks depend on the model catalogue

`UNSUPPORTED_AIRLINE` and `UNSUPPORTED_ROUTE_VALUES` need `ModelService.catalog()`. If the model is
unavailable those two checks are skipped and the response reports
`catalogue_checks_available: false` — the engine never guesses a catalogue and never flags every row
as unsupported because the model failed to load.

## 6.5 Data-quality summary

`GET /api/v1/data-intelligence/quality` returns:

- stored observations by status, provider and cabin; distinct route and airline counts; earliest and
  latest observation time;
- the rejection and warning code counts from the 20 most recent jobs in the caller's owner scope;
- the complete check catalogue with each rule's severity (the same list the UI renders).

## 6.6 Tested behaviour

`backend/tests/test_phase23_data_quality.py` (26 tests) pins each rule, including: symbol/comma fare
parsing, NaN/inf rejection, epoch and offset timestamps, the three timestamp fields staying
independent, fingerprint stability and sensitivity, unknown airline/city as warnings, unsupported
currency and cabin as rejections, same-origin rejection, duplicate detection (database and in-batch),
outlier flagging with a 32-row group, **no** outlier call for a 2-row group, conflicting provider
references, both ordering rejections, and the count invariant in `summarise()`.
