# Phase 7 — Final Report
## Production Deployment, CI/CD, Monitoring & SIH Final Submission — SIH26056

Date: 2026-11-16 · Repo: `freebuff/48c703b46fb31f49f94f0502` · Checkpoint: `phase-6-qa-complete`
(`b97972c`) · No model was retrained, no feature added, no endpoint removed.

---

## Executive Summary

Phase 7 took the Phase 6-verified system and prepared it for deployment and for the SIH submission. The
repository now has real history and a release tag; the application was run in **production mode**
(two uvicorn workers, JSON logs, PostgreSQL 16, shared-key auth) and passed an **18-point live smoke
test** on the production frontend build; CI gained gated staging/production delivery workflows; and the
full SIH package (technical documentation, 13-slide outline, speaker notes, demo script, 34-question
viva) is complete.

One deployment-blocking defect was found and fixed: **the documented `CORS_ORIGINS` value crashed the
application at import time**, so the container could never have booted. It was invisible until the
compose environment was reproduced outside Docker.

No public deployment exists: this environment has **no Docker daemon** (socket is `root:docker`,
`NoNewPrivs: 1`) and **no cloud provider credentials**. Those are access blockers, not code failures, and
they decide the release status below.

**Decision: DEPLOYMENT BLOCKED.**

---

## Environment

| Item | Value |
|---|---|
| OS / kernel | Ubuntu 24.04 userland, Linux 6.1.102, containerised (`NoNewPrivs: 1`) |
| CPU / RAM | 8 vCPU, 15 GiB |
| Python / Node | 3.12.3 / 26.13.0 |
| PostgreSQL | 16.2 (bundled binaries), `127.0.0.1:5433`, real server |
| Docker | client 29.1.3, Compose 2.40.3, **daemon unreachable** |
| Browser | Chromium (Cloud panel) only; Firefox/WebKit cannot launch |
| Model | Random Forest `phase3-v1.0.0`, test MAE ₹2,613.28, R² 0.9531 |

## Test Results

| Suite | Result |
|---|---|
| Backend tests (incl. 8 PostgreSQL tests + 4 new config tests) | **114 passed** |
| Phase 2/3 regression | **69 passed** |
| Frontend (vitest) | **42 passed** |
| TypeScript / production build | clean / ✓ 1.3 MB |
| API contract (Phase 6) | 41/41 |
| Ruff / Bandit | clean / 0 issues |
| Live smoke (production build) | **18/18** |
| Backup restore drill | **5 rows → 5 rows**, Alembic version preserved |
| Workflows YAML validity | 3/3 parse with expected jobs |

Totals: **225 automated tests** (114 + 69 + 42) plus the 41 contract checks and 18 live smoke checks,
0 failures. Nothing was skipped to obtain a green result.

## Integration Results

Live run against the production build (Delhi→Mumbai IndiGo Economy, 15 days): `POST /predict` **200**,
fare **₹3,390.58**, interval **₹1,519.43 – ₹5,261.73** (80 % nominal / 81.92 % measured), `persisted:true`,
model `phase3-v1.0.0`. Explanation: **12 contributions**, reconstruction
`₹21,047.50 + ₹27,250.60 − ₹16,154.66 = ₹32,143.44 ✓`. History listed stored rows with the shared key
(401 without). Invalid input blocked client-side; unknown route renders the in-app 404; mobile 390×844
has 0 px overflow; **0 console errors**; HTTPS on the preview origin.

## Database Results

PostgreSQL 16.2 verified again after the environment restore: `alembic upgrade head` persists
`prediction_history` (+ `alembic_version`), 15 columns, 4 indexes, 2 CHECK constraints, unique
`request_id`, tz-aware timestamps, numeric round-trips, rollback, 20-thread concurrency. Writes flowed
through the deployed runtime (`persisted:true`). Backup/restore tested into a scratch database and
cleaned up.

## Container Results

- **Configuration: PASS.** `docker compose config` interpolates; deliberately fails without
  `POSTGRES_PASSWORD`; backend Dockerfile is non-root with a `/ready` healthcheck.
- **Build/run: BLOCKED.** `permission denied` on `/var/run/docker.sock`; no sudo; no rootless runtime.
  Image build, container networking, volume persistence, restart behaviour and graceful shutdown remain
  **unverified**. A frontend Dockerfile still does not exist.

## Security Results

Fixes this phase: `CORS_ORIGINS` parsing (crash), API key constant-time comparison (Phase 6). Verified:
no secrets in repo or bundle, allowlisted CORS, size cap, input allowlists, no stack traces/DSNs,
`npm audit` 0, non-root image spec. Open: shared-key single history namespace (HIGH), in-process rate
limiting (MEDIUM), no CSP/security headers (MEDIUM), `pyarrow` advisory in the offline path (MEDIUM).
No security control was disabled to make anything work.

## Performance Results

Unchanged from Phase 6 measurements, re-observed at runtime: `/predict` p50 **35 ms**, `/explain` ≈
140 ms, **72 req/s at 50 users with 0 errors**, 93 % of one core, 352 MiB per worker. Production config
runs 2 workers; each loads its own model copy (~350 MiB) and own rate-limit bucket — documented as the
first scaling trade-off.

## Accessibility Results

No regression: the shipped build keeps the Phase 6 fixes (axe 0 violations at 1440×900, keyboard-operable
drawer, chart text equivalent). Firefox/WebKit still **untested** (engines cannot launch here); custom
domain TLS and provider headers were not available to test.

## Defects Fixed

| # | Defect | Root cause | Fix | Regression test |
|---|---|---|---|---|
| P1 | API cannot start with the documented compose env (`CORS_ORIGINS` comma list) | pydantic-settings JSON-decodes `list[str]` before validators | `Annotated[list[str], NoDecode]` + JSON-aware split | `backend/tests/test_config_env.py` (4 tests) |
| P2 | Staging preview proxy pointed at port 8000 | stale preview process + `setsid env` argument order in the runner script | free-port helper, correct `setsid env` usage, shared proxy config for `preview` | runtime verification (proxy 200s) |
| P3 | Repository had no meaningful history | nothing had ever been committed | single import commit + annotated tag, ignore rules audited | `git status` clean, no secrets tracked |

## Known Limitations

No departure date or booking timestamp → no seasonality and **no future-date accuracy**; metrics come
from a group-disjoint split, not a chronological backtest; MAE ₹2,613.28 with p90 absolute error
₹7,186.82 and +₹297.78 bias; Hyderabad–Bangalore Business is a known weak route and Business intervals
are wide (half-width ₹9,971.65, 78.39 % coverage); historical estimates only, never live fares; SHAP is
associational; single shared API key with one history namespace; in-process rate limiting; single-host
deployment; container runtime, cross-browser behaviour, custom domain and hosted monitoring are
**unverified**.

## Deployment Readiness

### **DEPLOYMENT BLOCKED**

Why not READY FOR STAGING: a staging deployment did not happen. There is no provider account, no
credentials, no domain and no Docker daemon, so the required conditions — a live deployed URL, container
runtime verification, HTTPS on a project domain, and provider-level monitoring/backups — are unmet.

What *is* established: the application runs correctly in production mode; every check that can be
executed here passes (114 + 69 + 42 tests, 18/18 smoke, restore drill, valid delivery workflows); the one
defect that would have broken the first container boot is fixed and covered by tests.

To unblock (in order):
1. Run the stack on a Docker-enabled host — `docs/phase_7/docker_runtime_report.md` §3 lists every command.
2. Create the staging host + managed Postgres, add `STAGING_HOST`, `STAGING_SSH_KEY`, `STAGING_URL`;
   `deploy-staging.yml` then performs build → migrate → restart → smoke.
3. Register a domain (or use an institutional subdomain) and bind it at the edge; enable HSTS + CSP.
4. Enable provider snapshots (or the cron in `backup_recovery_plan.md`) and one uptime alert on `/ready`.
5. Promote with `deploy-production.yml` (release tag + `production` environment approval).

## Next Recommended Phase

**Phase 8 — Hosted Staging & Production Rollout:** provision the Docker host and managed PostgreSQL,
execute the blocked checks, close per-user authentication/authorization, externalise rate limiting, add
security headers, and run the SIH demo against the hosted URL. The submission material built here is
ready to present regardless of that rollout.
