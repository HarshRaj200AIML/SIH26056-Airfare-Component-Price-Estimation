# Phase 8 — Hosted Staging & Production Rollout

**Status: DEPLOYMENT BLOCKED.** This phase produced a complete, validated deployment package and
two production-safety fixes, but no public URL exists: this environment has no container runtime and
no cloud account, so nothing could be hosted. Every report below states what was actually executed.

| Stage | Deliverable | Result |
|---|---|---|
| 1 | Cloud provider evaluation | ✅ PASS — comparison of 6 options, costed recommendation |
| 2 | Authorization / infrastructure | ⛔ BLOCKED — requires a paid account; exact asks listed |
| 3 | Docker host provisioning | ⛔ BLOCKED — kernel-level (no cgroup delegation); compose configs ✅ |
| 4 | Managed PostgreSQL | ⛔ BLOCKED for managed; local PostgreSQL 16.2 verification ✅ |
| 5 | Production secrets | ✅ PASS (contract + fail-fast) / ⛔ GitHub Secrets not configurable here |
| 6 | Staging deployment | ⛔ BLOCKED — no host |
| 7 | Public frontend/API integration | ⚠️ NOT RUN publicly; contract battery ✅ against production build |
| 8 | Domain and HTTPS | ⛔ BLOCKED — no domain, no DNS access |
| 9 | CI/CD execution | ⚠️ NOT RUN on GitHub; every CI command executed locally ✅ |
| 10 | Monitoring and alerting | ⚠️ Instrumentation ✅ / alert destination ⛔ |
| 11 | Backup and restore | ✅ PASS for the drill (2 → 2 rows) / ⛔ no managed backups |
| 12 | Public smoke testing | ⛔ BLOCKED — no public URL to test |
| 13 | Production rollout | ⛔ NOT AUTHORIZED — awaiting user |
| 14 | SIH submission validation | ✅ PASS — claims audited against the running app |

## What changed in the repository

| Change | Why |
|---|---|
| `backend/app/core/config.py` | Production refuses to start without `API_KEY`; validation errors no longer echo secrets |
| `backend/tests/test_config_env.py` | 3 new tests (118 total) pinning that behaviour |
| `backend/app/services/explanation_service.py` + schema | `other_contributions_inr`: the top-8 list under-counted the estimate by ₹978.56 |
| `frontend/Dockerfile`, `frontend/nginx.conf` | **CI referenced `frontend/Dockerfile`, which did not exist** — the `docker` CI job could not have passed |
| `deploy/docker-compose.prod.yml`, `deploy/Caddyfile` | Production stack: API + nginx SPA + Caddy TLS edge, managed DB by DSN |
| `deploy/bootstrap-host.sh` | Idempotent host bootstrap: Docker CE from Docker's official apt repo with **pinned versions, held** and the signing key pinned by SHA-256 (the `curl \| sh` installer is gone), ufw, log caps, directories |
| `deploy/Caddyfile.local`, `deploy/docker-compose.local.yml` | Run the same production stack on a **local host** (`localhost`, Caddy internal CA, no HSTS) without a domain or cloud account |
| `deploy/.env.production.example` | Production variable contract, no values |
| `qa/start_staging.sh` | `free_port` aborted the whole script under `pipefail` when a port was free — the runtime could not start on a clean host |
| `.gitignore` | `.env.production` / `.env.staging` now ignored |

## Verified in this phase

- Backend **118 passed**, ruff clean, Bandit **0 issues** (all severities).
- Production contract battery on the production-mode runtime: `/health` 200 (9 ms), `/ready` 200
  (5 ms), `/model-info` 200 (23 ms), Economy **₹3,390.58** [₹1,519.43, ₹5,261.73], Business
  **₹32,143.45**, explain 8 shown + 12 omitted reconciling to `₹21,047.50 + ₹12,074.51 − ₹978.56
  = ₹32,143.45`, history
  `401` without key / `200` with, invalid `days_left` `422`, unknown route `404`.
- Fail-fast: `ENVIRONMENT=production API_KEY=""` → startup aborts with an actionable message and **no**
  database password in the traceback (verified with a sentinel password).
- Backup/restore: production-style `pg_dump -Fc` (5,771 bytes), restore into a scratch DB, **2 → 2
  rows**, `alembic_version` identical, scratch dropped.
- `docker compose config` valid for both stacks; the production stack fails closed without
  `API_IMAGE` / `APP_DOMAIN`.

## To unblock (needs the user, in this order)

1. **Authorize a host.** Recommended: one VPS (2 vCPU / 4 GB) with Docker, ≈ $5–12/month — see
   `cloud_provider_evaluation.md`.
2. **Authorize a managed PostgreSQL** (Neon free tier is enough for the demo) and send the DSN
   through GitHub Secrets / the host env file — never through chat.
3. **Point a hostname** at the VPS (A/AAAA record) so Caddy can obtain TLS.
4. **Create the GitHub repo + secrets** (`STAGING_HOST`, `STAGING_SSH_KEY`, `STAGING_USER`, and the
   `STAGING_URL` variable), then dispatch `deploy-staging.yml`.
5. **Approve the production release** separately, after staging smoke tests pass.

No paid resource has been created, no domain bound, no production database touched, and no release
tag pushed.

## Reading order

`phase_8_final_report.md` (decision + evidence) → `docker_host_verification.md` (why Stage 3 blocks) →
`cloud_provider_evaluation.md` (what to buy) → `secrets_configuration_report.md` (what to set) →
`production_release_report.md` (what to approve).
