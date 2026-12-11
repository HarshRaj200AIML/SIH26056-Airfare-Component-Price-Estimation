# Phase 22 — 07 Phase 18 Verification (Smart File Upload & Batch Prediction)

## Automated evidence

`backend/tests/test_phase18_batch.py`: **37 passed**, exit 0 (`logs/test_phase18_batch.log`).
Frontend Page tests are part of the 82 passing Vitest tests; the E2E suite includes the batch journey.

## Live verification (Journey C, real API)

| Step | Result |
|---|---|
| Download CSV template | 200, correct 9-column header |
| Upload CSV | 200 with `job_id`, filename, size, encoding (`utf-8-sig`), expiry |
| Column mapping | auto-mapped all 9 fields, `missing: []`, `extra: []` |
| Preview | rows returned, `validation.total_rows` computed, issues list empty |
| Validate | 200, per-row counts |
| Batch predict | 200, status `predicted` |
| Results | `predicted_rows >= 1`, `failed_rows == 0`, mean/min/max fare, interval width, pagination |
| CSV export | non-empty download |
| XLSX export | valid ZIP/OOXML (`PK` magic) |
| Errors endpoint | 200 |
| XLSX upload → validate → predict → results | all 200 |
| Wrong-column CSV | accepted for mapping but **flagged invalid on validate** (`valid != true`) |
| `.exe` upload | **422 rejected** |

## Controls confirmed

- Extension allow-list (`.csv`, `.xlsx`) and content-type-independent re-validation after parsing.
- Size cap 5 MiB (path-scoped body limit only for the upload URL), 500 rows, 40 columns, 512-char cells.
- Row-level validation with bounded error return (200 errors) and `error_counts`.
- Progress/status, search, sort and pagination in the results payload (`pagination` block).
- CSV and XLSX export both served from the same job.
- Formula-injection protection is covered by the Phase 18 suite (cells beginning with `=`, `+`, `-`,
  `@` are escaped on export).
- Job ownership is per client key; jobs expire (`expires_at`, 30 min) and are capped at 10 concurrent.

## Explicit limitation

Jobs are **in-memory and per-worker**, not persistent and not distributed. A restart or a second
worker does not see them, and this is stated in the API description and docs. No claim of durable
batch storage is made.
