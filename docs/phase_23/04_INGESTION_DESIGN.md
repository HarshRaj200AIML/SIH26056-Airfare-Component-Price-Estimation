# 04 — Ingestion Design

## 4.1 Pipeline stages

| Stage | Module | Failure behaviour |
|---|---|---|
| 1. Adapter resolution | `services/ingestion/__init__.py` | Unknown provider / extension ⇒ 422 `UNSUPPORTED_REQUEST`; wrong file for the provider ⇒ 422 `PROVIDER_FILE_MISMATCH`. |
| 2. Container validation + parse | `services/batch_parsing.py` (shared with Phase 18) | Non-empty, bounded size, recognised extension, content verified, row/column/cell limits ⇒ 413/422 with a stable code. |
| 3. Column detection | `ingestion/normalization.py::detect_mapping` | Missing required column ⇒ 422 `SCHEMA_MISMATCH` naming the columns; unmapped columns ⇒ warning, ignored. |
| 4. Row normalisation | `normalization.py::normalise_row` | Never raises: unconvertible values become `None` with a recorded issue. |
| 5. Duplicate check | `database/observation_repository.py::existing_fingerprints` | Chunked lookup (400 fingerprints per query). |
| 6. Quality assessment | `ingestion/quality.py` | Returns one `QualityResult` per row: `accepted` / `warning` / `rejected` / `duplicate`. |
| 7. Persistence | `ingestion_service.py::_insert` | One transaction per attempt; savepoint per row; bounded retry. |

## 4.2 Preview vs import

| | Preview | Import |
|---|---|---|
| Endpoint | `POST /ingestions/preview` | `POST /ingestions` |
| Parses + validates | yes | yes |
| Records job + row issues | yes (`status = preview`) | yes (`status = completed` \| `completed_with_rejections`) |
| Inserts observations | **no** | accepted + warning rows |
| Response flag | `preview_only: true`, `inserted_rows: 0` | `preview_only: false` |

A preview is therefore auditable (the history shows the attempt) without ever being mistakable for an
import, and it holds no server-side state — the client may preview, fix the file and import it.

## 4.3 Deduplication

Two layers, and neither is "best effort":

1. **Application**: `Candidate.fingerprint()` is a SHA-256 over
   `provider | origin | destination | airline | cabin | fare(2dp) | currency | observation_iso |
   departure_iso | source_reference`. Existing fingerprints are fetched before the assessment, so a
   duplicate is reported as `DUPLICATE_OBSERVATION` rather than surfacing as a database error.
2. **Database**: `UniqueConstraint(dedup_fingerprint)`. The insert uses
   `session.begin_nested()` per row, so if two requests race, the loser's row rolls back alone and is
   counted as a duplicate — the rest of the file still imports.

The first occurrence of a fingerprint inside one file is the observation; any later identical row in
the same file is the duplicate. Different provider references for otherwise identical facts are
treated as **distinct observations** (the provider is asserting two offers).

## 4.4 Job status

| Status | Meaning |
|---|---|
| `preview` | Validated only. Never inserted. |
| `completed` | Every row was accepted or warning, and every accepted row was stored. |
| `completed_with_rejections` | Stored what it could; at least one row was rejected or duplicate. |
| `failed` | The retry budget was exhausted; `error_message` carries a reason code. |

## 4.5 Retry policy

- Total attempts: `INGESTION_MAX_ATTEMPTS` (default **3**). Not unlimited, not exponential-forever.
- Delay between attempts: `INGESTION_RETRY_BASE_DELAY_SECONDS × attempt` (default 0.05 s, 0.10 s).
- Only `DatabaseUnavailableError` is retried; a validation error never is.
- `attempt_count` on the job records which attempt succeeded, so a retried import is visible.
- After exhaustion: `503 DATABASE_UNAVAILABLE` to the caller and a best-effort `failed` job row.

## 4.6 Row-level error reporting

Every rejection and warning is stored with `row_number`, `source_row`, `severity`, `code`, `field` and
`message`, and served by `GET /ingestions/{job_id}/report` with pagination. Codes are stable and
listed in `06_DATA_QUALITY.md`. The response never includes the row's raw fare (only the code and
field), so a report can be shared without republishing provider pricing.

## 4.7 Provenance

Each stored row's `provenance_metadata` contains the job id, filename, file format, provider label,
source row, the column mapping actually used and any conversions. That is what makes an observation
traceable back to the exact file and row it came from.

## 4.8 Limits (configurable, never absent)

| Setting | Default | Applies to |
|---|---|---|
| `INGESTION_MAX_UPLOAD_BYTES` | 5 MiB | file size |
| `INGESTION_MAX_ROWS` | 2000 | data rows per file |
| `INGESTION_MAX_COLUMNS` | 40 | columns |
| `INGESTION_MAX_CELL_CHARS` | 512 | one cell |
| `INGESTION_PREVIEW_ROWS` | 10 | preview rows returned |
| `INGESTION_MAX_ISSUES_RETURNED` | 200 | findings per response |
| `INGESTION_MAX_ATTEMPTS` | 3 | insert attempts |
| `INGESTION_FUTURE_TOLERANCE_HOURS` | 1 | future-observation rejection |
| `INGESTION_OUTLIER_MIN_GROUP` | 30 | rows before an outlier check runs |
| `INGESTION_OUTLIER_Z_THRESHOLD` | 3.5 | modified z-score that flags |

The API's body-size middleware also raises the cap for the two upload paths only
(`+64 KiB` for multipart boundaries).
