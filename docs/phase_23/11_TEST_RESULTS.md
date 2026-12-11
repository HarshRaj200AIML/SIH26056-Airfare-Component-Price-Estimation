# 11 — Test Results

Every command below was run in the project root with no Git operation. Logs are in
`artifacts/phase_23/logs/`.

## 11.1 Backend

| # | Command | Result | Exit | Log |
|---|---|---|---|---|
| 1 | `PYTHONPATH=. .venv/Scripts/python.exe -m pytest backend/tests -q -rs` | **443 passed, 14 skipped** (110.1 s) | **0** | `logs/pytest_backend_full.log` |
| 2 | `pytest backend/tests/test_phase23_ingestion.py` | 31 passed | 0 | `logs/phase_subsets.log` |
| 3 | `pytest backend/tests/test_phase23_data_quality.py` | 27 passed | 0 | `logs/phase_subsets.log` |
| 4 | `pytest backend/tests/test_phase18_batch.py` | 37 passed | 0 | `logs/phase_subsets.log` |
| 5 | `pytest backend/tests/test_phase19_explanations.py` | 35 passed | 0 | `logs/phase_subsets.log` |
| 6 | `pytest backend/tests/test_phase20_optimization.py` | 17 passed | 0 | `logs/phase_subsets.log` |
| 7 | `pytest backend/tests/test_phase21_model_evaluation.py` | 21 passed | 0 | `logs/phase_subsets.log` |

Baseline before Phase 23 was 385 passed / 10 skipped for command 1. The change is exactly
+58 passing tests and +4 PostgreSQL-gated skips.

**14 skips, all with the same explicit reason** (`TEST_POSTGRES_URL is not set (no PostgreSQL server
available)`): 4 in `test_phase23_postgres.py`, 6 in `test_postgres_integration.py`, 2 in
`test_phase9_schema.py`, 2 in `test_phase14_alerts.py`/`test_phase16_integration.py`. No test was
skipped for any other reason and none was weakened.

Pre-existing, unchanged: `tests/test_validation.py` (repo-root Phase 2 suite) cannot be collected in
this virtualenv because `pandera` is declared but not installed. It is not part of `backend/tests` and
was not touched.

## 11.2 Frontend

| # | Command | Result | Exit | Log |
|---|---|---|---|---|
| 8 | `npx vitest run` | **86 passed / 14 files** | **0** | `logs/vitest_full.log` |
| 9 | `npm run typecheck` (`tsc -b --noEmit`) | clean | **0** | `logs/typecheck.log` |
| 10 | `npm run build` | 43 assets, built in 604 ms | **0** | `logs/build.log` |
| 11 | `npx vitest run src/pages/DataIntelligencePage.test.tsx` | 4 passed | **0** | (same suite) |

Baseline was 82 passed / 13 files; Phase 23 adds 4 tests in one new file.

## 11.3 Lint and security tooling

| Command | Result | Exit |
|---|---|---|
| `ruff check` over every Phase 23 Python file | **All checks passed** | 0 |
| `ruff check app tests` (whole backend) | 40 findings, all pre-existing in Phase 21–22 test modules; **none in Phase 23 files** | 0 (report only) |

## 11.4 New test inventory

`backend/tests/test_phase23_ingestion.py` (31):

providers and authorization (2), preview writes nothing (2), import persistence + provenance (2),
count invariant, re-import idempotency, row-level report, timestamp ordering (3 cases), naive-UTC
warning, minutes conversion, XLSX round trip, provider/file mismatch, unknown provider, empty file,
wrong extension, observation filters + pagination, fare history aggregation, mixed-currency
suppression, job history/pagination, unknown job 404, quality summary, API-key auth, owner scoping,
persistence-disabled 503s, formula injection inertness, no secret/path leaks, control characters,
model hash unchanged, `/predict` still works, migration up/down round trip, index inventory.

`backend/tests/test_phase23_data_quality.py` (27):

alias mapping, missing columns, catalogue canonicalisation, symbol/comma fares, non-numeric fares,
epoch and offset timestamps, three independent timestamps, fingerprint stability and sensitivity,
accept path, unknown airline/city warnings, unsupported currency, invalid cabin, same-origin route,
duplicate (database), duplicate (in batch), outlier with a 32-row group, no outlier with 2 rows,
provider-reference conflict, both ordering rejections, summary counts.

`backend/tests/test_phase23_postgres.py` (4, skipped here):

table existence after upgrade, unique fingerprint prevents double counting, JSON provenance + job/issue
round trip, downgrade/upgrade round trip.

`frontend/src/pages/DataIntelligencePage.test.tsx` (4):

live-unavailable messaging + disabled provider, preview counts and `preview only` badge, import
confirmation with stored count, historical-record (never live) labelling.

## 11.5 Manual / live verification

| Check | Evidence |
|---|---|
| Real migrations on a throwaway SQLite DB, then preview + import through TestClient | `artifacts/phase_23/smoke_ingestion.py` output |
| Real HTTP against the restarted API on `127.0.0.1:8011` | `evidence/*_response.json` |
| Preview wrote 0 rows; import stored 6; re-import stored 0 | `evidence/import_response.json`, `evidence/observations_response.json` |
| Page rendered against the live API with 6 observations, 3 routes, 2 jobs | browser snapshot; console clean, all XHR 200 |
| Model hash unchanged before/after | `evidence/model_hashes_baseline.txt`, `evidence/model_hashes_final.txt` |

## 11.6 Not verified

- PostgreSQL behaviour (no server) — code path only.
- A browser-driven file upload (jsdom/MSW tests and real HTTP import cover the logic).
- Concurrent imports racing the unique constraint (the savepoint path is exercised by the retry
  design and unit-level reasoning, not by a two-request race test).
