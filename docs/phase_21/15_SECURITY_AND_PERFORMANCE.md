# 15 — Security and Performance

## Security posture

The dashboard is read-only and evidence-only.

- No user-supplied path reaches the filesystem. The service resolves fixed artifact names under `Settings.phase20_artifacts_dir`.
- No unsafe deserialisation: only JSON and CSV are parsed; no pickle/joblib is opened by the dashboard.
- No model training or candidate loading on any dashboard request. Pytest monkeypatches `joblib.load` to raise and calls all nine endpoints successfully.
- No database writes.
- Pagination is bounded (`limit` 1–100 for route/airline, 1–20 for cabin; offset ≥ 0).
- Query enums reject the active model and unknown sort/order values with HTTP 422.
- Missing evidence returns a structured 503 (`EVALUATION_DATA_UNAVAILABLE`), not a stack trace or fake fallback.
- Error envelopes use the existing exception handlers; no filesystem path, secret or traceback is returned.
- Existing rate limiting covers `/api/v1/model-evaluation`; the dedicated test proves the third request over a limit of 2 is 429.
- The dashboard is public read-only like `/model-info`; it contains aggregate model evidence, not user history or credentials.

### Tests that enforce this

- `test_no_filesystem_paths_or_secrets_leak` scans all nine response texts for absolute path fragments, evidence paths, joblib, key/secret/password words and tracebacks.
- `test_dashboard_never_loads_a_model_or_trains`.
- `test_invalid_query_parameters_are_rejected`.
- `test_rate_limiting_covers_dashboard`.
- `test_missing_artifact_returns_structured_unavailable`.

## Security audit results

| Tool | Command | Exit | Result |
|---|---|---:|---|
| Bandit | `python -m bandit -q -r backend/app` | **0** | 0 findings; empty log (`artifacts/phase_21/logs/bandit.log`) |
| pip-audit | `python -m pip_audit -r requirements.txt --format json` | **1** | 8 pre-existing advisory entries in 3 packages (`pip_audit.log`) |
| npm audit (prod) | `npm audit --omit=dev --json` | **0** | 0 vulnerabilities (`npm_audit_prod.json`) |

pip-audit details preserved from Phase 20: pyarrow 21.0.0 (PYSEC-2026-113, duplicate advisory entries), pytest 8.4.2 (PYSEC-2026-1845, duplicate), black 25.12.0 (three advisory entries). No project requirements/lockfiles were changed by Phase 21. These are pre-existing, not introduced by the dashboard.

## API performance

`artifacts/phase_21/benchmark_api.py` made 30 measured requests per endpoint against the local uvicorn process. The benchmark process used `RATE_LIMIT_PER_MINUTE=10000` only to avoid the normal 120/minute limiter cutting off the 270+ requests; application code and evidence reads were unchanged. The final local server is back on the normal configured limit.

| Endpoint | Median | P95 | Min | Max |
|---|---:|---:|---:|---:|
| overview | 15.67 ms | 26.00 ms | 3.90 ms | 31.05 ms |
| models | 14.92 ms | 22.91 ms | 3.27 ms | 27.65 ms |
| comparison | 15.51 ms | 27.17 ms | 3.47 ms | 28.81 ms |
| routes (limit=100) | 15.70 ms | 27.24 ms | 2.81 ms | 27.35 ms |
| airlines (limit=100) | 15.10 ms | 27.75 ms | 2.07 ms | 29.21 ms |
| cabins | 15.11 ms | 26.79 ms | 2.60 ms | 29.16 ms |
| residuals | 15.33 ms | 17.01 ms | 2.99 ms | 28.00 ms |
| experiments | 15.29 ms | 17.16 ms | 2.31 ms | 27.87 ms |
| limitations | 15.17 ms | 26.83 ms | 3.72 ms | 28.24 ms |

Value checks in the same run: active `original_random_forest`, 5 models, 30 routes, Economy delta `4.6898%`.

Payload sizes from the route smoke: 798 B–8,781 B. The service caches parsed evidence once per process, so the first request after startup is slower than later requests; the benchmark warms each endpoint once before measuring.

### Memory

The API process working set after the benchmark was **262,684,672 bytes (250.5 MiB)** with private memory 969,535,488 bytes. This is the whole process, including the loaded Phase 3 model and application dependencies; it is not an isolated dashboard-only measurement, so no separate dashboard memory claim is made.

## Frontend performance

- Production build succeeded; dashboard chunk is 55.81 kB (13.78 kB gzip).
- E2E dashboard journey completed in ~5.1 s at 1440×900 including all assertions.
- No separate browser render-timing instrumentation was added; that is not claimed as a measured performance number.

## Not tested

PostgreSQL, Redis, Docker and Caddy were not available and were not started. No claim is made that those deployment services were verified in Phase 21.
