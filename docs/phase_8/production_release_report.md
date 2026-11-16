# Stage 13 — Production Rollout

**Result: NOT AUTHORIZED / BLOCKED.** No release tag was created, no production infrastructure was
created, and no production database was touched. This document is the pre-flight review plus the exact
approvals required.

## 1. Pre-flight review (required items and their true state)

| # | Review item | State | Evidence |
|---|---|---|---|
| 1 | Security findings | ⚠️ 1 fixed this phase, 4 open by design | `API_KEY` fail-fast **fixed**; open: shared single key (all history visible to any key holder), in-process rate limiting, no per-user auth, CSP unverified live |
| 2 | Backup status | ✅ drill passed locally, ⛔ no managed backups | 2 → 2 rows restored into a scratch DB, `alembic_version` identical |
| 3 | Database migrations | ✅ one forward migration, applied and re-verified | `0001_create_prediction_history` |
| 4 | Environment variables | ✅ contract complete and fail-closed | `deploy/.env.production.example`, `secrets_configuration_report.md` |
| 5 | CORS | ✅ exact-origin, same-origin proxying in production | nginx `/api` proxy; placeholder origin must be replaced |
| 6 | HTTPS | ⛔ not issued | no domain; Caddy config ready |
| 7 | Monitoring | ⚠️ signals + thresholds defined, destination unwired | `monitoring_verification.md` |
| 8 | Rollback instructions | ✅ application rollback automated; DB rollback is manual and destructive | `deploy-production.yml` rollback step |

Unresolved **critical** security issues: none in code. Unresolved **high**: the single shared API key
means anyone with the key can read every prediction in history. Acceptable for a demo deployment,
not for real users — stated plainly in the SIH material.

## 2. Release plan (what happens when approved)

1. `git tag -a v1.0.0 -m "SIH26056 release 1.0.0" && git push origin v1.0.0` — **not done**; requires
   push authorization.
2. CI runs on the tagged commit (`ci.yml` on `main` + the tag-triggered production pipeline build).
3. Preflight: model artefact present, release docs present.
4. `pg_dump --format=custom` of the production DSN → `/srv/sih26056/backups/pre-deploy-<ts>.dump`.
5. `alembic upgrade head` inside the new image (forward-only).
6. `docker compose up -d --no-deps api web edge`.
7. Readiness loop (30 × 5 s) → `/health` → `/predict` → `/predict/explain`.
8. Watch logs and the alert thresholds for 30 minutes; record the image digest and migration revision.
9. On failure: re-deploy the recorded previous image; if a migration caused the failure, restore the
   pre-deploy dump (destructive, requires sign-off).

## 3. Approval required from the user (each is a separate decision)

| # | Action | Cost / risk | Status |
|---|---|---|---|
| A | Create a VPS (2 vCPU / 4 GB) | ≈ $5–12/month, recurring | ⛔ awaiting |
| B | Create a managed PostgreSQL (Neon Free recommended) | $0 (free tier) | ⛔ awaiting |
| C | Register/bind a hostname and create a DNS record | ≈ $10/year + DNS access | ⛔ awaiting |
| D | Create the GitHub repository, push the branch, add secrets | repo access | ⛔ awaiting |
| E | Trigger staging deployment | runs on the host only | ⛔ awaiting A–D |
| F | Approve the production tag `v1.0.0` and its environment gate | production traffic | ⛔ awaiting E |

Nothing above can be completed from this workspace: it has no cloud credentials, no authenticated
GitHub session, and no container runtime.

## 4. What is genuinely ready

- Release image build definition for both services (`backend/Dockerfile`, `frontend/Dockerfile`).
- Validated production compose stack (parses; fails closed on missing `API_IMAGE`/`APP_DOMAIN`).
- Edge TLS + HSTS + CSP (`deploy/Caddyfile`), host hardening (`deploy/bootstrap-host.sh`).
- Migration + backup + rollback sequence in `deploy-production.yml` (two documented edits pending: compose
  file path, and a DSN-based backup instead of `docker compose exec db pg_dump`).
- A deployment gate that refuses to boot production without an API key.
- 118 backend tests, 69 regression tests, 42 frontend tests, Bandit 0, ruff clean, contract battery green.

## 5. Release version

`1.0.0` is the intended release version and is what `/health` and `app_version` report. No tag exists
in this repository, so the release is **not** published.
