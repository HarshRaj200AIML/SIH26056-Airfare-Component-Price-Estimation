# 06 — Remaining Limitations

Carried forward from Phase 17.1 with this phase's status. Items closed in 17.2 are marked closed and
kept for traceability.

## 1. PostgreSQL is unverified — unchanged, highest

**Status: not tested (no server).** No PostgreSQL test has ever run for this project on this machine.
8 + 2 skips. Migrations, `timestamptz`, `NUMERIC`, checks, FKs, advisory lock, concurrent DDL,
rollback and repository behaviour are all unexecuted on the target engine.

**Why it persists:** no `psql`/`pg_dump`/`pg_ctl`/`initdb`, no service, no container runtime, no embedded
server package, and this phase forbids installing external infrastructure without authorisation.

**To close:** authorise a disposable local PostgreSQL 16 (container or local install), then run the
commands in `01` and `03`. Never against the application database.

## 2. PostgreSQL backup/restore never executed — unchanged

**Status: not tested.** Only shell syntax. The executed drill is SQLite only (Phase 17.1).

## 3. Rate limiting is per-process

**Status: accepted limitation.** In-memory sliding window; N workers ⇒ N × limit; restart resets buckets;
no per-key quota. Redis contract documented (`docs/phase_17_1/06_REDIS_READINESS.md`), not implemented.

## 4. Single shared API key

**Status: accepted limitation (single-tenant by design).** A valid key reads all stored history; alert
ownership is a scope label, not authorisation; no rotation overlap, no failed-auth lockout.

## 5. Dependency lock is stale

**Status: deferred, unchanged.** `requirements.lock.txt` disagrees with the installed environment
(fastapi, sqlalchemy, numpy, pandas) and is consumed by no build; the image installs ranges from
`backend/requirements.txt`. No dependency was changed in this phase. A hashed runtime lock plus a
separate training lock is the recommended fix.

## 6. Accepted Phase 3 test failure

**Status: accepted limitation.** `test_model_info_has_no_paths_or_secrets` fails on missing
`reports/phase3/bias_by_cabin.csv` and `error_by_route.csv`. Cannot be regenerated. Not weakened.

## 7. Root Phase 2/3 suite cannot collect

**Status: not tested.** `pytest tests` fails at collection: `ModuleNotFoundError: No module named
'pandera'`. Separate environment from the API stack; installing `pandera` would pull a newer pydantic
into the frozen Phase 3 environment.

## 8. No metrics, tracing or alerting

**Status: unchanged.** Structured logs plus `/health` and `/ready` only; `/health` returns 200 while
degraded by design, so orchestrators must probe `/ready`. Nothing alerts on readiness failure.

## 9. Frontend image has no `USER` directive

**Status: unchanged.** `frontend/Dockerfile` (nginx:1.27-alpine) runs as root, unlike the API image
(uid 10001). Unexecuted (no Docker).

## 10. Production Compose/workflow path never executed

**Status: unchanged.** Phase 17.1's fixes are statically validated (9 tests). The backup step, image
pull, migration, health gate and rollback have not run on a host. Staging still passes `IMAGE=` to a
Compose file that is not in this repository.

## 11. Real reverse proxy never used

**Status: unchanged.** Proxy trust is tested in-process with real middleware and real header/peer
inputs, not against live nginx/Caddy. TLS/HSTS/CSP headers are configuration-reviewed only.

## 12. Evidence is environment-dependent

**Status: noted.** The full backend suite took 125.70 s this phase versus 48.42 s in Phase 17.1 on the
same machine (shared with a browser and dev servers). Timing is not used to claim any improvement.

## Closed in Phase 17.2

| Item | Was | Now |
|---|---|---|
| `npm audit` unavailable | registry endpoint error, exit 1 (17.1) | **closed** — frontend and qa both report 0 vulnerabilities, exit 0 |
| E2E only cited from a previous phase | not re-run in 17.1 | **closed** — 14 passed, 47.4 s, re-run this phase |
| `qa/node_modules` missing | pruned between turns | **restored** from the committed lockfile (`npm ci`, exit 0) |
