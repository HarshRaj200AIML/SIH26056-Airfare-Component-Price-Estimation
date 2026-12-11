# 13 — Limitations

Each item is either **BLOCKED** (cannot be done in this environment) or **NOT VERIFIED** (code exists
but was not executed against the real dependency). Nothing here is silently omitted.

## BLOCKED

| # | Limitation | Reason |
|---|---|---|
| 1 | **No live fare provider.** `live_data_available: false` everywhere; `POST /ingestions/provider` returns 503. | No authorised provider endpoint, permission or credential exists. Inventing one would be fabrication and scraping an airline site is prohibited without explicit permission. The adapter contract is implemented and tested; the data source is not. |
| 2 | **No PostgreSQL execution.** 4 Phase 23 tests (plus 10 pre-existing) skip with `TEST_POSTGRES_URL is not set`. | No PostgreSQL server may be installed without approval. Migration/repository code is dialect-neutral and SQLite-tested; PG-specific behaviour is unexecuted. |
| 3 | **No Redis, Docker, proxy, TLS or scheduled worker.** | Out of scope and not permitted here. Ingestion is synchronous by design. |
| 4 | **`tests/test_validation.py` (repo-root Phase 2 suite) cannot be collected.** | `pandera` is declared in `requirements.txt` but absent from this virtualenv. Pre-existing; unrelated to Phase 23. |

## NOT VERIFIED

| # | Limitation | What was done instead |
|---|---|---|
| 5 | Concurrent imports racing the unique `dedup_fingerprint`. | Savepoint-per-row insert and the unique constraint make the outcome well-defined; the retry path and duplicate accounting are tested sequentially, not under a real race. |
| 6 | A browser-driven file upload on the running dev server. | jsdom + MSW tests cover the preview/import UI; the same request path was exercised over real HTTP with curl against the live API. No synthetic browser upload was performed. |
| 7 | Performance under PostgreSQL, concurrency or multi-worker deployment. | Single-process SQLite benchmark only (`12_PERFORMANCE_REPORT.md`). |
| 8 | Outlier detection on a real historical distribution. | The rule needs ≥ 30 rows in a route+cabin group; it is unit-tested with a 32-row synthetic group. With imported data this small it correctly declines to flag. |

## Deliberate product limitations (documented behaviour, not defects)

1. **Imported observations never feed the model.** The Phase 3 pipeline and artifact are untouched;
   the observation table is not readable by the predictor. New data can only inform *future* model
   experiments, and only after a real collection window exists.
2. **No live/current price claim.** Every observation response carries `is_live: false` and
   `data_classification: imported_historical`.
3. **Single-tenant prototype.** Observations are a shared corpus; only ingestion *jobs* and their
   reports are owner-scoped (matching the Phase 4/18 posture where the whole deployment is one tenant
   unless an API key is configured).
4. **No deletion or editing of observations.** There is no update/delete endpoint: an observation is
   an immutable record of what a provider said. Corrections arrive as new observations.
5. **Supported currencies are a fixed allow-list** (INR, USD, EUR, GBP, AED, SGD, QAR, THB, MYR, LKR,
   NPR, BDT). A different currency is rejected rather than converted — this system has no FX source
   and will not invent a rate.
6. **Cabin classes are Economy and Business** — the model's universe. First/Premium are rejected with
   `INVALID_CABIN` rather than mapped silently.
7. **Mixed-currency route history suppresses aggregates** instead of summing different currencies.
8. **Timestamps without an offset are assumed UTC** (with a warning), because the alternative —
   guessing a local zone — would fabricate a fact.
9. **Synchronous import.** A 2,000-row file occupies a worker thread for ~2 s; there is no queue,
   progress streaming or cancellation.
10. **No CSV/XLSX export** of observations in Phase 23, so no spreadsheet re-interpretation path
    exists (formula injection is inert by construction).

## Data currently in the local development database

`artifacts/dev_ui.db` holds **6 observations imported from
`artifacts/phase_23/samples/sample_fare_observations.csv`**, whose `source_provider` is
`sample_schema_example` and whose references are `SAMPLE-01…06`. They are **demonstration rows for a
schema example, not market data**, and they exist only in the gitignored local dev database. The
sample file is labelled as such; nothing in the API or UI presents them as live or as real fares, and
`07_DATABASE_DESIGN.md` / `14_BACKUP_AND_RESTORE.md` explain how to remove them.
