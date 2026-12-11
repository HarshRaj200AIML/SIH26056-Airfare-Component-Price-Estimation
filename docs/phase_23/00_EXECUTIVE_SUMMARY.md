# Phase 23 — Data Intelligence & Real-Time Airfare Data Foundation

**Status:** COMPLETE — with documented limitations (see `13_LIMITATIONS.md`).
**Scope:** a structured airfare-observation foundation (schema, ingestion, quality engine, APIs,
frontend) added on top of the completed Phase 1–22 system, without touching the Phase 3 model.
**No deployment, no Git operation, no cloud resource and no paid service was used.**

## What was built

| Layer | Delivered |
|---|---|
| Database | 3 new tables (`fare_observations`, `ingestion_jobs`, `ingestion_row_issues`), Alembic revision `0004_phase23_fare_observations` with a working `downgrade()` |
| Ingestion | Provider adapter interface, CSV adapter, XLSX adapter, authorized-API adapter (disabled by default), normalisation, schema validation, duplicate detection, job status, row-level errors, provenance, bounded retry |
| Quality | 19 rules split into **rejected** (13) and **warning** (8, some shared codes) — missing fields, currency, fares, timestamps, ordering, duplicates, routes, airlines, cabins, outliers, suspicious provider records, schema mismatch |
| API | 9 endpoints under `/api/v1/data-intelligence` (providers, quality, ingestions list/preview/import/provider-import/job/report, observations, fare-history) |
| Frontend | `/data-intelligence` page: provider status, import + preview, validation results, counts, ingestion history, observation search, route fare history, provenance, explicit live-data-unavailable banner |
| Tests | 62 new tests (58 SQLite/unit, 4 PostgreSQL-gated) |
| Docs | these 16 reports plus `artifacts/phase_23/` evidence, logs, backups and samples |

## Headline numbers

- Backend regression: **443 passed, 14 skipped, exit 0** (pre-Phase-23 baseline from the same command:
  385 passed / 10 skipped; the four extra skips are the new PostgreSQL-gated tests).
- Frontend: **86 tests passed / 14 files, exit 0**; typecheck exit 0; production build exit 0.
- Ruff over every Phase 23 Python file: **all checks passed**.
- Model integrity: `models/phase3/best_model.joblib` SHA-256
  `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` — **unchanged**.
- Ingestion latency (SQLite, TestClient): 10 rows preview 22.8 ms / import 27.0 ms; 500 rows preview
  112.0 ms / import 243.2 ms median. Observation search 13.2 ms; fare history 20.4 ms.

## Key decisions

1. **No live feed is claimed.** The authorized-provider adapter exists as a contract and stays
   `available: false` until `FARE_PROVIDER_NAME`, `FARE_PROVIDER_API_ENDPOINT` and
   `FARE_PROVIDER_API_KEY` are set by an operator who holds permission. No airline API was invented
   and no website is scraped.
2. **Preview is a real dry run.** A preview records a job and its findings but inserts zero
   observations; the response carries `preview_only: true` and `inserted_rows: 0`.
3. **Rejected vs warning is explicit.** A rejected row is never stored; a warning row is stored with
   `data_quality_status = 'warning'`. Outliers are always warnings — nothing is deleted on evidence
   this system does not have.
4. **Four timestamps are separate facts.** observation, collection, departure and booking times are
   independent columns with enforced ordering rules; none is ever substituted for another.
5. **Duplicates are stopped twice.** An application-level fingerprint check plus a unique
   `dedup_fingerprint` constraint, so a re-import or a race cannot double-count a fare.
6. **The Phase 3 model is untouched.** Phase 23 reads the model's catalogue (airlines/cities) for
   coverage *warnings* only; it never calls the model, never retrains, never alters the pipeline, and
   the prediction API is unchanged.
7. **Imported data is labelled everywhere.** Every observation response carries `is_live: false` and
   `data_classification: imported_historical`; the UI prints "Imported historical record · not a live
   fare".

## What is genuinely not done

- No authorized live provider is configured, so **live fare data is unavailable by design** — the API
  and UI say so rather than implying otherwise.
- PostgreSQL was not available; 4 PostgreSQL-specific ingestion tests are skipped with an explicit
  reason.
- No scheduler/worker: ingestion is synchronous and bounded, like the Phase 18 batch path.
- The 6 observations now in the local development database came from
  `artifacts/phase_23/samples/sample_fare_observations.csv`, whose rows are tagged
  `sample_schema_example`. They are demonstration rows, not market data.

## Recommendation for Phase 24 (not started)

Obtain one authorised provider (or a licensed historical dataset) and run it through this pipeline;
add observation-backed research features only after a real collection window exists. See
`15_ACCEPTANCE_REPORT.md` for the suggested scope.
