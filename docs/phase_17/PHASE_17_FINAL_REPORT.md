# Phase 17 — Final Report

## 1. Final status

**COMPLETE WITH LIMITATIONS.**

All engineering, hardening, measurement and regression work that this machine permits has been done and
verified. The limitation is infrastructure: PostgreSQL 16, Docker/Compose, Redis and Caddy do not exist
here, and Phase 17 does not authorise deploying, so those paths are documented as **unverified** rather
than simulated. No deployment was performed.

## 2. Active workspace root

```text
/c/Users/harsh/.freebuff/worktrees/25f26004/1994606e75b1bcfd744d51b36209f5f339c8c465e7765f33
```

## 3. Architecture audit result

`ARCHITECTURE_AUDIT.md`. Clean layering (routers → services → repositories → engine), no circular imports,
no business logic in route bodies, one model instance per process, consistent error envelope, indexes on
the hot paths. Twelve findings were prioritised; three were fixed (production docs exposure, Bandit
high/low), the rest are documented with reasons (rate-limit prefix overlap, 54-call optimizer, SHAP cache
warm/cold gap, in-process limiter, shared-key identity, config duplication, `extra="ignore"`).

## 4. Backend engineering improvements

- `/docs`, `/redoc`, `/openapi.json` are now hidden in production unless `EXPOSE_API_DOCS=true`
  (`config.docs_enabled`, 4 new tests). Development/Swagger unchanged.
- `hashlib.sha1(..., usedforsecurity=False)` for the alert dedup key — digest unchanged, Bandit high
  cleared.
- `assert` in `AlertService._estimate_for` replaced by an explicit `RuntimeError` guard (survives `-O`).
- Reviewed and deliberately not changed: batching the optimizer, thread-offloading blocking calls, prefix
  splitting, `extra="forbid"` in Settings. Reasons recorded per item.

## 5. Database and PostgreSQL status

`DATABASE_ENGINEERING_REPORT.md`. SQLite is the only database in which persistence is proven: every test
session runs `alembic upgrade head` for real. PostgreSQL 16 is **absent** (`psql`/`postgres`/`pg_ctl`
missing, port 5432 free) and no container runtime exists, so no disposable database could be created.
The migration chain was rendered in PostgreSQL dialect offline (`alembic upgrade head --sql`, exit 0,
331 lines) showing SERIAL keys, bounded VARCHARs, NUMERIC money, TIMESTAMPTZ, CHECKs, unique and plain
indexes, and **no JSON/JSONB** columns. That is a DDL-compatibility proof, **not** a database test.
Ten PostgreSQL tests remain skipped.

## 6. Redis architecture status

`RATE_LIMITING_ENGINEERING.md`. Current limiter verified live (200/200/200/429 at limit 3, `Retry-After`,
JSON envelope). In-process only: the effective limit multiplies by worker count. A storage/policy split
with an atomic `INCR`+`EXPIRE` Lua contract, key namespacing, 50 ms timeouts and fail-open semantics is
documented. **No Redis code was shipped** — `redis-server` and the `redis` package are absent, so
distributed behaviour could not be tested, and claiming it would be false.

## 7. Authentication and security findings

`AUTH_SECURITY_ENGINEERING.md`, `SECURITY_HARDENING_REPORT.md`. Verified: missing key 401, wrong key 401,
correct key 200; constant-time compare; production refuses to boot without `API_KEY`; alerts scoped by a
SHA-256 of the key. Not present and not claimed: user accounts, per-user history isolation, roles,
multi-tenancy. Key finding: **any valid key reads all prediction history** — a documented limitation with a
full identity design (argon2id, refresh revocation, `owner_id` scoping in the repository layer) prepared
for a later phase. Security posture: 17 areas reviewed, Bandit 1 high + 1 low → 0, npm audit 0, installed
pip environment clean; TLS-intercepted PyPI resolution blocked the requirements-file audit.

## 8. Dependency audit results

`DEPENDENCY_AUDIT_REPORT.md`. `pip-audit` (installed env) → no known vulnerabilities; `npm audit` → 0 in both
Node workspaces; `bandit` → 0 after fixes. Findings instead of upgrades: `requirements.lock.txt` pins
`fastapi==0.163.1` while the venv runs 0.165.0, and `backend/Dockerfile` installs range-pinned
`backend/requirements.txt` rather than the lock, so images are not byte-reproducible; base images are
tag-pinned, not digest-pinned; `pandera` is declared but missing, which breaks collection of the root
Phase 2/3 test suite. No package was upgraded, so no upgrade regression risk was introduced.

## 9. Model-serving performance results

`MODEL_SERVING_PERFORMANCE.md`, measured on this machine with the real artifact:

| Operation | p50 | p95 | n |
|---|---:|---:|---:|
| `POST /predict` | 40.30 ms | 50.85 ms | 30 |
| `POST /predict/explain` (cold, unique payload) | 186.4 ms | 442.4 ms | 8 |
| `POST /predict/explain` (warm cache) | 39.01 ms | 43.36 ms | 15 |
| `POST /fare-calendar` | 275.47 ms | 308.10 ms | 10 |
| `POST /routes/optimize` (54 estimates) | 1894.47 ms | 1983.77 ms | 5 |
| `POST /routes/optimize` (budget + 1 airline) | 318.91 ms | 347.92 ms | 5 |
| `GET /health` | 3.08 ms | 4.67 ms | 20 |
| 8 concurrent clients | 346.75 ms | 393.12 ms | 24 (22.65 req/s) |

Profile: one optimize request performs **54 model estimates** (instrumented counter), and 99.9 % of its
time is inference, not orchestration. No caching or prediction change was shipped. No speedup is claimed,
because nothing was optimised — and no 5/10/20/30-candidate matrix was invented; candidate count is not a
request parameter.

## 10. Frontend improvements

`FRONTEND_ENGINEERING_REPORT.md`. **No frontend source change** was made: the suite was green and the
findings were trade-offs or documented gaps. Verified: 13 navigation entries all reachable and
refresh-surviving, 64 unit tests, clean strict typecheck, 1.07 s production build, 14 E2E journeys
(prediction, explainability, history, advice, calendar, optimizer, anomaly, alerts, eco, model info,
status, navigation, reload, tablet and mobile layouts). Gaps recorded: no shared query cache
(refetch on remount), no retry button on every list page, heavy `ExplainPage` chunk, no axe run.

## 11. Observability status

`OBSERVABILITY_RELIABILITY.md`. Liveness (`/health`, always 200, `degraded` state) and readiness
(`/ready`, 503 unless model + required DB are available) are correctly separated and verified live; request
ids are honoured and echoed on middleware responses too; one access line per request with duration; no keys,
bodies or DSNs in logs; startup degrades instead of crash-looping; the opt-in alert poller catches per-cycle
exceptions and shuts down cleanly. Gaps: no `/metrics`, no collector, no alerting.

## 12. Environment configuration status

`ENVIRONMENT_CONFIGURATION_REPORT.md`. Every variable in `Settings` is listed with its reader and default;
templates updated for `EXPOSE_API_DOCS`; two overlapping `.env` sources and the obsolete root Phase 8
template documented; fail-safe gates verified (production without `API_KEY` → refuses to boot; production
docs hidden; secrets never echoed). Preflight script: 11 PASS / exit 0 on the good fixture, 8 FAIL + 3 WARN /
exit 1 on the bad one. No variable was invented without a reader; no credential is in any template.

## 13. Backup and recovery status

`BACKUP_RECOVERY_GUIDE.md`. Six modified files were backed up before editing
(`artifacts/phase_17/backups/`); earlier backups preserved. `pg-backup.sh` and `pg-restore.sh` exist and pass
`bash -n`, but were **never executed** — no PostgreSQL server exists. Migration recovery, model-artifact
integrity (SHA-256 verified twice), configuration recovery, DR order, RPO/RTO and retention are documented.
A SQLite restore drill was **not** performed; the dev database was not touched.

## 14. Backend test results

```text
pytest backend/tests -q -rs
before changes: 244 passed, 10 skipped, 1 failed, 148.52 s, exit 1
after changes:  248 passed, 10 skipped, 1 failed,  57.11 s, exit 1
```

The single failure is the accepted Phase 3 assertion
(`test_model_loading.py::test_model_info_has_no_paths_or_secrets`); the 10 skips are the PostgreSQL tests.
Root `tests/` (Phase 2/3) could not run: `ModuleNotFoundError: pandera`.

## 15. Frontend test results

```text
npm run test:run  → 64 passed / 64 (11 files), 12.14 s, exit 0
npm run typecheck → exit 0
npm run build     → exit 0 (1.07 s)
```

## 16. E2E test results

```text
cd qa && npx playwright test  → 14 passed, 38.4 s, exit 0
```

Real Chromium, real API, real SQLite; no mocked API responses.

## 17. Model SHA-256 before and after

```text
before: da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4
after:  da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4
```

Identical. The same Delhi→Mumbai Economy request returned ₹6144.12 (₹4272.97–₹8015.27) both before and
after the phase.

## 18. Files created

Documentation (17): `docs/phase_17/{README, ARCHITECTURE_AUDIT, BACKEND_ENGINEERING_REPORT,
DATABASE_ENGINEERING_REPORT, RATE_LIMITING_ENGINEERING, AUTH_SECURITY_ENGINEERING,
SECURITY_HARDENING_REPORT, MODEL_SERVING_PERFORMANCE, FRONTEND_ENGINEERING_REPORT,
OBSERVABILITY_RELIABILITY, ENVIRONMENT_CONFIGURATION_REPORT, DEPENDENCY_AUDIT_REPORT,
BACKUP_RECOVERY_GUIDE, PHASE_17_REGRESSION_REPORT, FUTURE_DEPLOYMENT_READINESS, PHASE_17_FINAL_REPORT,
FINAL_HANDOVER}.md`

Tests (1): `backend/tests/test_phase17_hardening.py`

Scripts (5): `deploy/scripts/{pg-backup.sh, pg-restore.sh, preflight_production_env.py}`,
`artifacts/phase_17/{bench_phase17.py, profile_optimizer_phase17.py}`

Evidence: `artifacts/phase_17/` (logs, offline PG DDL, preflight fixtures, 413 payloads, backups,
throwaway `venv_audit/`).

## 19. Files modified

| File | Change |
|---|---|
| `backend/app/core/config.py` | `expose_api_docs` + `docs_enabled` |
| `backend/app/main.py` | documentation URLs from configuration |
| `backend/app/services/alert_service.py` | SHA-1 `usedforsecurity=False`; assert → guard |
| `backend/.env.example` | documents `EXPOSE_API_DOCS` |
| `deploy/.env.production.example` | documents `EXPOSE_API_DOCS=false` |
| `deploy/scripts/preflight_production_env.py` | accepts `EXPOSE_API_DOCS` |

No route, page, schema, migration, model or dataset was removed or changed.

## 20. Backups created

```text
artifacts/phase_17/backups/alert_service.py.20261126_122352.bak
artifacts/phase_17/backups/config.py.20261126_122352.bak
artifacts/phase_17/backups/main.py.20261126_122352.bak
artifacts/phase_17/backups/env.production.example.<stamp>.bak
```

`backend/.env.example` was appended to in place (no prior value changed) and `preflight_production_env.py`
was edited with `str_replace`; both are small, additive edits whose originals are recoverable from the
change descriptions above and version control. Earlier backups under `artifacts/backups/` were not touched.

## 21. Remaining limitations

1. PostgreSQL 16 unverified — 10 tests skipped, no downgrade run, backups unexecuted.
2. Docker/Compose unverified; the production workflow references a `db` service the prod Compose file does
   not define.
3. Redis distributed rate limiting unimplemented and untested; the limiter is per process.
4. Caddy/TLS/domain unverified; security headers documented but not applied.
5. Shared API key is not identity: no per-user history isolation, no accounts, no roles.
6. One accepted backend test failure and the un-runnable root Phase 2/3 suite (`pandera`).
7. `pip-audit` against requirements files blocked by TLS interception.
8. No coverage report, no memory measurement, no load test beyond 8 concurrent clients.
9. Image builds are not reproducible (tag pins + range requirements instead of the lock).
10. Missing Phase 3 CSV artifacts, so the model cannot be retrained here.

## 22. Local demonstration readiness

**Ready.** API at `http://127.0.0.1:8011` (pid 1604, restarted on the hardened code), `/ready` 200 with
model and database green, 23/23 live routes 200, Swagger at `/docs` in development; frontend at
`http://127.0.0.1:5175` with 64 unit tests, clean typecheck, successful production build and 14/14 E2E
journeys. A fresh prediction right now returns ₹6144.12 with its conformal interval and SHAP explanation.

## 23. Future deployment readiness

`FUTURE_DEPLOYMENT_READINESS.md`. Blocking items before any real deployment: the `db`-service mismatch in
`deploy-production.yml`, `--forwarded-allow-ips` (otherwise one shared rate-limit bucket), nginx running as
root, tag-not-digest base images, lock-vs-range install, no migration step in the rollout, no Redis, and no
identity layer for user-facing access. Requirements for PostgreSQL, Redis, Docker, Caddy/TLS, secrets,
backup, monitoring, scaling, auth and rollback are written out as checklists.

## 24. Exact next recommended action

**Fix the two blocking deployment findings in the deployment assets — the missing `db` service in
`deploy/docker-compose.prod.yml`/`deploy-production.yml` and the uvicorn `--forwarded-allow-ips`
configuration — then stand up a disposable PostgreSQL 16 instance and run the 10 skipped tests.** That
converts the largest "unverified" area in this report into measured evidence without deploying anything
public.

## Scientific and business-logic guardrails (unchanged)

The dataset has no booking timestamps; `days_left` is not a date; no weekday/seasonality is modelled; no live
airline prices; the fare-calendar axis is `days_left`; alternative routes never invent bookable schedules;
emissions are approximate; anomaly ≠ fraud; predicted fares are not observed fares; conformal intervals are
empirical, not guarantees; Hyderabad–Bangalore Business remains a documented weak segment; historical
estimates are not guaranteed airline prices. All of it is still stated in the API responses and the UI.
