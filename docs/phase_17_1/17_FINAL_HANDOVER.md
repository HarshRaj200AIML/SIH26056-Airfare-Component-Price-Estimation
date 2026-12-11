# 17 — Final Handover

**Phase 17.1 status: COMPLETE WITH LIMITATIONS.**
Not production-ready, not deployed, and no claim is made about the production database engine.

## What was fixed

1. **Production backup no longer targets a non-existent service.** `deploy-production.yml` dumped via
   `docker compose exec -T db`, but `deploy/docker-compose.prod.yml` deliberately has no `db` service
   (external PostgreSQL via `DATABASE_URL`). It now reads `DATABASE_URL` from the running api container,
   converts the SQLAlchemy suffix for libpq, dumps with `postgres:16-alpine`, fails on an empty dump, and
   skips explicitly on a first deployment. No database service was added and no persistence semantics
   changed.
2. **Deployments actually roll out the new image.** The workflow set `TAG=`, which Compose never reads,
   while the manifest requires `${API_IMAGE}`. Deploy and rollback now set `API_IMAGE`. Before this, a
   "successful" deploy kept the old image.
3. **Host bootstrap installs a discoverable manifest.** The manifest is installed as
   `/srv/sih26056/docker-compose.yml`, the name plain `docker compose` finds, and the printed next steps
   match.
4. **Proxy trust is explicit, tested and spoof-resistant.** New `TRUSTED_PROXY_IPS` (IPs/CIDR, wildcard
   rejected at startup and by preflight) + `backend/app/core/client_ip.py`; uvicorn now runs with
   `--no-proxy-headers` so there is one owner. Direct clients are identified by peer address; behind a
   configured proxy the forwarded chain is walked from the right, so a forged prefix cannot pick a
   bucket. Different clients no longer share one bucket.
5. **Rate-limiter memory is bounded** (stale buckets pruned past 10 000 entries).
6. **A regression check exists for deployment config** — 9 static tests that fail if a workflow
   references a Compose service that does not exist, if the `db` reference returns, or if the image
   variable regresses.

## What was tested and passed

| Check | Result |
|---|---|
| Backend suite | 274 passed, 10 skipped, 1 failed (exit 1) |
| New Phase 17.1 tests | 26 passed (11 proxy/rate-limit, 9 deployment config, 6 auth) |
| Frontend unit | 64 passed / 11 files (exit 0) |
| Frontend typecheck | clean (exit 0) |
| Frontend build | clean, 0.805 s (exit 0) |
| E2E (real browser, real API) | 14 passed (exit 0) |
| Route smoke | 24/24 × 200 (exit 0) |
| Bandit (`backend/app`) | 0 issues (exit 0) |
| pip-audit (installed env) | 0 known vulnerabilities (exit 0) |
| pip-audit (`-r backend/requirements.txt`) | 0 known vulnerabilities (exit 0) — Phase 17's TLS block did not recur |
| Preflight fixtures | good 0 failures (exit 0); wildcard and invalid both exit 1 with the right FAIL |
| SQLite backup/restore drill | PASS — overwrite refused, integrity `ok`, 3 rows restored, revision and `NUMERIC` precision intact (exit 0) |
| Alembic head | `0003_phase12_16_integration`, unchanged |
| Model SHA-256 | unchanged before/after |
| YAML / `bash -n` | 3 workflows + 3 Compose files parse; 3 shell scripts clean |

## What failed

- `backend/tests/test_model_loading.py::test_model_info_has_no_paths_or_secrets` — **accepted Phase 3
  limitation**. `reports/phase3/bias_by_cabin.csv` and `reports/phase3/error_by_route.csv` are missing
  and cannot be regenerated (training CSVs gone). The test was not edited, skipped or weakened.
- Root `pytest tests` (Phase 2/3 suite) — collection error, `ModuleNotFoundError: No module named
  'pandera'`. Pre-existing; that environment is separate from the API stack.
- `npm audit` (frontend and qa) — `audit endpoint returned an error`, exit 1. **Not obtained**; Phase 17's
  0-vulnerability result stands as the last measurement and no dependency changed since.

## What was skipped / could not run

- 10 PostgreSQL integration tests — `TEST_POSTGRES_URL is not set (no PostgreSQL server available)`.
- Redis limiter — not implemented, not tested (no Redis).
- Docker/Compose execution, image build, deployment workflow, Caddy/TLS/edge headers — no runtime, and
  deployment is prohibited.
- Cold SHAP re-measurement, memory profiling, accessibility audit, npm audit.

## What remains unverified

PostgreSQL (migrations, constraints, `timestamptz`, `NUMERIC`, advisory lock, concurrent DDL,
backup/restore), Redis, real reverse-proxy behaviour, TLS/CSP/HSTS execution, the production Compose
path end to end, and the staging workflow's image variable (its Compose file is not in this repository —
not guessed).

## Model integrity

- SHA-256 before and after: `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` — **unchanged**.
- Loads: yes. Version metadata: `phase3-v1.0.0`, Random Forest, 20 features.
- Canonical prediction (IndiGo, Delhi→Mumbai, 2.17 h, 0 stops, 15 days, Economy): **₹3390.58**
  (₹1519.43–₹5261.73) — identical before and after, and identical to the Phase 4 documentation.
- **Correction:** Phase 17's "₹6144.12 for the same request" is not reproducible and no payload for it
  exists in that evidence. Recorded as a Phase 17 documentation error, not a regression; no model
  artefact, calibration or preprocessing file was touched.

## Did any existing feature change?

No. Prediction, explanation, Buy Now vs Wait, fare calendar, route/budget optimizer, anomaly detection,
alerts, eco intelligence, history, catalog and the frontend are behaviourally untouched. The only
runtime behaviour change is **who is considered the client** for rate limiting and access logging, and
that is stricter, not looser. All 24 routes answer 200 and all 14 E2E journeys pass.

## Files created and modified

Full detail with diffstats, line-ending proof and backup paths: **`artifacts/phase_17_1/FILE_INVENTORY.md`**.

- **Modified (9):** `backend/app/core/config.py`, `backend/app/core/middleware.py`,
  `backend/app/main.py`, `backend/Dockerfile`, `.github/workflows/deploy-production.yml`,
  `deploy/bootstrap-host.sh`, `deploy/scripts/preflight_production_env.py`, `backend/.env.example`,
  `deploy/.env.production.example`.
- **Created:** `backend/app/core/client_ip.py`; three test modules
  (`test_phase17_1_proxy_trust.py`, `test_phase17_1_deployment_config.py`, `test_phase17_1_auth.py`);
  `artifacts/phase_17_1/` (scripts, logs, fixtures, backups, disposable drill databases,
  `FILE_INVENTORY.md`); `docs/phase_17_1/` (18 reports).
- **Deleted:** none.

## Current running state at handover

- API: `http://127.0.0.1:8011`, `/ready` 200, `/health` 200, `/docs` 200, canonical prediction
  ₹3390.58 (₹1519.43–₹5261.73). Started as a persistent process (`process_start`, PID 32360).
- UI: `http://127.0.0.1:5175`, 200, and its `/api` proxy to the API returns 200 (PID 31564).
- The workspace's `frontend/node_modules` had been removed between turns (the earlier test, build and
  E2E runs used the tree while it existed). It was restored with `npm ci --no-audit --no-fund`
  (exit 0, 243 packages from the committed lockfile), the dev server was restarted, and the unit suite
  re-run on the restored tree: **64 passed, exit 0** (`logs/frontend_unit_after_reinstall.txt`).
- `qa/node_modules` was removed too and was **not** reinstalled; the E2E result above is from the run
  made before that pruning, and re-running E2E would first need `npm ci` in `qa/`.

## Backups

`artifacts/phase_17_1/backups/*.20261126T084559Z.bak` — one per modified file, taken before editing,
timestamp recorded in `.stamp`. Phase 17 backups under `artifacts/phase_17/backups/` are untouched.

## Remaining risks (ranked, detail in `16_REMAINING_RISKS.md`)

1. PostgreSQL behaviour completely unverified.
2. Rate limiting is per-process (limit × worker count; resets on restart).
3. Proxy trust depends on setting `TRUSTED_PROXY_IPS` correctly on the host.
4. The production Compose/workflow path has never been executed; staging's image variable is unknown.
5. Dependency lock is stale; image builds are range-reproducible only.
6. Single shared API key: any holder reads all history; no rotation, no lockout.
7. The accepted Phase 3 test failure keeps the suite red.
8. `npm audit` unavailable this session.
9. No metrics/tracing; nothing alerts on `/ready` 503.
10. Frontend image runs without a `USER` directive.
11. Benchmark variance exceeds any code effect; environment-dependent evidence.

## Exact next recommended engineering action

**Stand up a disposable PostgreSQL 16 and run the 10 skipped tests, then the backup/restore scripts
against it.** It is the largest unverified surface, it needs no authorisation beyond a local container,
and it converts the highest risk into evidence:

```bash
docker run --rm -d --name pg17_1 -e POSTGRES_PASSWORD=disposable_only \
  -e POSTGRES_USER=airfare -e POSTGRES_DB=airfare_test -p 127.0.0.1:55432:5432 postgres:16-alpine
TEST_POSTGRES_URL=postgresql+psycopg2://airfare:disposable_only@127.0.0.1:55432/airfare_test \
  PYTHONPATH=. ./.venv/Scripts/python.exe -m pytest backend/tests/test_postgres_integration.py -v
DATABASE_URL=postgresql://airfare:disposable_only@127.0.0.1:55432/airfare_test \
  bash deploy/scripts/pg-backup.sh
```

Then, in order: verify the backup restores into a second disposable database; implement the Redis
limiter contract in `06_REDIS_READINESS.md`; produce a hashed runtime dependency lock. Deployment
remains out of scope until those are done.
