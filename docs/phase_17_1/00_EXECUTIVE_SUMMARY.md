# Phase 17.1 — Executive Summary

**Status: COMPLETE WITH LIMITATIONS.**

Phase 17.1 was a remediation and verification pass on the SIH26056 airfare component. Nothing was
deployed, no public infrastructure was created, no Git command was run, the Phase 3 model was not
retrained or replaced, and no business behaviour was changed. Every code change is minimal, backed up
and covered by a new test.

## What changed

| # | Change | Type | Evidence |
|---|---|---|---|
| 1 | Production Compose/workflow mismatch fixed: the pre-deploy backup no longer execs into a non-existent `db` service; it dumps the external database through the api container's `DATABASE_URL` with a `postgres:16-alpine` client. | Fixed | `02_CRITICAL_FINDINGS_REMEDIATION.md`, `backend/tests/test_phase17_1_deployment_config.py` |
| 2 | Workflow image selection fixed: `TAG=` (never read by Compose) replaced with `API_IMAGE=` for deploy and rollback, so the new image is actually rolled out. | Fixed | same |
| 3 | Host bootstrap installs the production manifest as `/srv/sih26056/docker-compose.yml`, the name plain `docker compose` discovers. | Fixed | same |
| 4 | Reverse-proxy trust moved into the application: `TRUSTED_PROXY_IPS` + `backend/app/core/client_ip.py`; uvicorn now runs with `--no-proxy-headers` so exactly one component owns the decision. Wildcards are rejected at startup and by preflight. | Fixed | `03_PROXY_AND_RATE_LIMIT_SECURITY.md`, `backend/tests/test_phase17_1_proxy_trust.py` |
| 5 | Rate-limiter bucket table bounded (stale-bucket pruning) so one bucket per client address cannot grow without limit. | Fixed | same |
| 6 | 26 new backend tests (11 proxy/rate-limit, 9 deployment-config, 6 auth). | Added | `15_COMPLETE_REGRESSION_MATRIX.md` |
| 7 | SQLite backup/restore drilled on disposable data, including overwrite refusal, integrity check and post-loss restore. | Verified | `13_BACKUP_AND_RECOVERY_REPORT.md` |
| 8 | `pip-audit -r backend/requirements.txt` now resolves (the corporate TLS interception seen in Phase 17 is gone): 0 known vulnerabilities. | Verified | `08_SECURITY_SCAN_REPORT.md` |

## What did not change

- Model artefact SHA-256 is identical before and after:
  `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4`.
- Alembic head is still `0003_phase12_16_integration`; no migration was added or edited.
- All 24 documented API routes answer 200 on the running API (smoke run after the changes).
- Frontend source was not touched: 64/64 unit tests, typecheck 0, build 0, E2E 14/14.

## Regression totals

| Suite | Result | Exit |
|---|---|---|
| Backend (`pytest backend/tests`) | **274 passed, 10 skipped, 1 failed** | 1 |
| Frontend unit (`npm run test:run`) | 64 passed / 11 files | 0 |
| Frontend typecheck | clean | 0 |
| Frontend build | clean | 0 |
| E2E (`npx playwright test`) | 14 passed | 0 |
| Route smoke (24 checks) | 24 × 200 | 0 |
| Bandit (`backend/app`) | 0 issues | 0 |
| pip-audit (installed env, requirements file) | 0 known vulnerabilities | 0 |
| npm audit (frontend, qa) | **not obtained — registry endpoint error** | 1 |
| Root Phase 2/3 suite | **collection error: `pandera` missing** | 2 |

The single backend failure is the accepted Phase 3 limitation
(`test_model_info_has_no_paths_or_secrets`, missing `reports/phase3/*.csv`). The 10 skips are the
PostgreSQL integration tests, which require `TEST_POSTGRES_URL`.

## What could not be verified

- **PostgreSQL 16** is not installed or reachable on this machine (no `psql`, `pg_ctl`, `initdb`, no
  service, no container runtime). The 10 PostgreSQL tests remain skipped and the online migration,
  constraints, numeric round-trip and advisory-lock behaviour remain **unverified on PostgreSQL**.
  Only the SQLite execution and the Phase 17 offline PostgreSQL DDL are evidence.
- **Redis** is not installed, so the shared-limiter contract is specified, not implemented or tested.
- **Docker/Caddy/TLS** are absent: every Compose and workflow change is statically validated only.
- **A real reverse proxy was not started.** Proxy trust is tested with real middleware and real
  header/peer inputs, which is the exact input the server would pass, but not against live nginx/Caddy.

## Honest correction to Phase 17 evidence

Phase 17 documented "the same Delhi→Mumbai Economy request returned ₹6144.12". The canonical payload
(IndiGo, Delhi→Mumbai, 2.17 h, zero stops, 15 days, Economy) returns **₹3390.58** (₹1519.43–₹5261.73),
which matches the Phase 4 API documentation for the same payload. Neither ₹6144.12 nor a payload that
produces it appears in the Phase 17 evidence. This is recorded as a Phase 17 documentation error, not
a regression: the model hash is unchanged and prediction code was not modified. See
`10_MODEL_INTEGRITY_REPORT.md`.

## Remaining risks (see `16_REMAINING_RISKS.md`)

1. PostgreSQL behaviour unverified (highest).
2. Rate-limit state is per-process; multi-worker deployments multiply the limit.
3. Single shared API key: a valid key reads all stored history (single-tenant by design).
4. Dependency lock file is stale relative to the installed environment.
5. `npm audit` could not run in this session.
