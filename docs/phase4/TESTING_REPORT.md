# Phase 4 — Testing Report

**Executed on 2026-11-15** · Python 3.12.3 · pytest 8 · FastAPI TestClient (httpx)

```
$ ./.venv/bin/python -m pytest backend/tests -q
102 passed in 7.20s

$ ./.venv/bin/python -m pytest tests -q
69 passed in 7.43s
```

**Total: 171 passing tests, 0 failures, 0 skipped.** The Phase 2/3 suites are unchanged and still green,
so the backend did not disturb the ML pipeline.

---

## 1. Backend suite (102 tests)

| File | Tests | Covers |
|---|---:|---|
| `test_health.py` | 8 | startup, `/`, `/health`, `/ready`, request-id echo + generation, `/docs` + `/redoc`, OpenAPI contains every endpoint, OpenAPI documents 422, structured 404 |
| `test_model_loading.py` | 9 | single load + reuse (object identity), artefact/inference-contract agreement, `/model-info` content and **no path/secret leakage**, limitations text, model-unavailable startup → degraded, `/ready` 503, `/predict` 503, catalog 503, prediction parity with the Phase 3 predictor |
| `test_prediction.py` | 12 | full response contract, cabin-specific interval widths (Economy ±1,871.15, Business ±9,971.65), Business > Economy, reproducibility + known value ₹3,390.58, `days_left` sensitivity, defaults reported as warnings, explicit slots, four stop spellings, case-insensitive airline/cabin, persistence to history, response fields match OpenAPI schema, latency recorded |
| `test_validation.py` | 32 | 19 mutated-payload rejections (unknown airline/cabin/city, out-of-support `days_left`/`duration`, negative/zero/absurd numbers, bad stops, empty strings, same-city in two casings, non-numeric, unknown field, malformed slot), 7 missing-field cases, allowed-values detail, trained-range detail, malformed JSON, wrong content type, no internals leaked, explanation endpoint validates too |
| `test_catalog.py` | 9 | 6 airlines, 30 directional routes, source/destination/both filters, empty filter result, per-cabin widths + measured coverage, 3 stop labels, 503 without model |
| `test_explanation.py` | 9 | attribution response shape, well-formed contributions and directions, **additivity** (baseline + positive + negative = point estimate ±₹1), parity with `/predict`, caching (`false` then `true`), `top_k` respected and validated, cabin dominance, 503 without model |
| `test_database.py` | 12 | migration created the table and all columns, `alembic_version` = `0001_create_prediction_history`, insert via `/predict`, read one by id, 404 for unknown id, pagination (order, disjoint pages, totals), invalid pagination rejected, predict survives DB outage, history 503 on outage, `/ready` 503 on outage, `/health` stays 200 degraded, persistence disabled behaviour |
| `test_security.py` | 11 | 429 + `Retry-After`, health exempt from the limiter, 413 on oversized body, API key enforced/absent/wrong, key never echoed, CORS allow + reject, 500 without traceback, SQL-injection payload rejected with table intact, request id on errors |

### Coverage mapping to the Phase 4 brief (§14)

| Required test | Where |
|---|---|
| API startup | `test_health.py` (all), `test_model_loading.py` |
| Health endpoint | `test_health.py` |
| Model loading | `test_model_loading.py` |
| Valid prediction | `test_prediction.py` |
| Invalid airline / route / same city / duration / days_left / cabin / stops | `test_validation.py` |
| Prediction interval generation | `test_prediction.py::test_interval_is_cabin_specific` |
| Explanation endpoint | `test_explanation.py` |
| Database insertion | `test_database.py::test_prediction_is_inserted` |
| Prediction history retrieval | `test_database.py` (list, get, pagination) |
| Database unavailable scenario | `test_database.py` (four tests) |
| Model unavailable scenario | `test_model_loading.py` (four tests) |
| Response schema correctness | `test_prediction.py::test_response_schema_matches_documented_contract`, `test_health.py::test_openapi_documents_validation_errors` |
| Model reproducibility | `test_model_loading.py::test_model_reproducibility_matches_phase3_predictor`, `test_prediction.py::test_known_value_is_reproducible` |
| API error handling | `test_validation.py`, `test_security.py` |

## 2. Test architecture

`conftest.py` avoids mocks for the things that matter:

* a **real Alembic migration** runs against a temporary SQLite file for every app fixture;
* the **real Phase 3 model** is loaded (no stubbed predictor), so parity with Phase 3 is meaningful;
* only genuinely external failures are simulated — an unreachable database (`127.0.0.1:1`) and a
  non-existent model directory — rather than monkeypatching the code under test;
* one test does monkeypatch `predict` to raise, purely to prove 500 responses do not leak a traceback.

Fixture matrix: `client` (healthy, session-scoped), `isolated_client` (fresh DB), `no_db_client`,
`no_model_client`, `rate_limited_client`.

## 3. Defects found and fixed during Phase 4

Every item below was a real failure observed while running, not a hypothetical.

| # | Defect | Symptom | Fix |
|---|---|---|---|
| 1 | CHECK constraints added via `op.create_check_constraint` | `alembic upgrade head` failed on SQLite (`NotImplementedError`) — this blocked the entire test suite | Constraints moved **inline** into `create_table` (works on SQLite and PostgreSQL) |
| 2 | Middleware raised exceptions instead of returning responses | Rate-limit / body-size failures would surface as 500 (Starlette does not route middleware exceptions to `@app.exception_handler`) | Middleware now builds its own JSON responses |
| 3 | `RequestContextMiddleware` was **inside** the limiters | Live 429 responses contained `"request_id": "-"` and produced no access log | Reordered: `CORS → RequestContext → RateLimit → BodySize → routes` |
| 4 | Forest trained with `n_jobs=2` | One-row `predict` cost **35.8 ms** in thread-batching overhead | `n_jobs=1` applied at load: 48.75 → **32.16 ms**, predictions bit-identical (guarded by the parity test) |
| 5 | Benchmark tripped the rate limiter mid-run | The 200-request benchmark returned 429s and the script crashed | Proven the limiter works; benchmarks now run with `RATE_LIMIT_PER_MINUTE=0` and the limiter is tested separately |
| 6 | Test asserted 404 for a UUID path parameter | Endpoint declares `prediction_id: int`, so the real answer is 422 | Assertion corrected to the actual contract (422) |
| 7 | Explanation cache test depended on test order | First call already `cached: true` because the fixture is session-scoped | Cache cleared explicitly at the start of that test |
| 8 | API-key test used an unmigrated SQLite file | `401` passed but the authorised call returned 503 | Test now runs migrations first |
| 9 | Interval note assertion was over-literal | Actual text says "not a guaranteed **airfare** range" | Assertion relaxed to the meaningful substrings |
| 10 | `HTTP_413_REQUEST_ENTITY_TOO_LARGE` deprecated in this Starlette | Warning on import | Replaced with the literal `413` |

## 4. Regression status of earlier phases

| Suite | Result |
|---|---|
| Phase 2 + 3 (`tests/`, 69 tests) | **69 passed** — unchanged, no Phase 2/3 source behaviour altered |

The only Phase 3 source change in Phase 4 is a **public alias** `FarePredictor.validate_payload()`
delegating to the existing `_validate()`. It adds a method; it changes no behaviour.

## 5. Static analysis

```
$ ./.venv/bin/ruff check backend
All checks passed!

$ ./.venv/bin/black --check backend
43 files would be left unchanged.
```

Configuration lives in `pyproject.toml` (line length 100, rules `E,F,I,UP,B,RUF`).

## 6. Deliberately not tested

* **Real PostgreSQL** — no server in this environment. The migration/SQL path is exercised on SQLite;
  PostgreSQL-specific behaviour is listed as unverified in `DATABASE_SCHEMA.md` §8.
* **Docker image build and container runtime** — no Docker daemon; only `docker compose config` was
  validated.
* **Multi-worker rate limiting, sustained load, and network-level latency** — benchmarks run
  single-process over loopback; see `PHASE4_FINAL_REPORT.md` §8 for measured numbers and their scope.
* **Frontend integration** — Phase 5.

## 7. Commands

```bash
./.venv/bin/python -m pytest backend/tests -q          # backend only
./.venv/bin/python -m pytest tests -q                  # Phase 2/3 regression
./.venv/bin/python -m pytest -q                        # both (pyproject testpaths)
./.venv/bin/python -m pytest backend/tests -v          # per-test detail
./.venv/bin/ruff check backend && ./.venv/bin/black --check backend
```
