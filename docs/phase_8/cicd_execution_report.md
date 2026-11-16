# Stage 9 — CI/CD Execution

**Result: NOT RUN on GitHub** (no authenticated repository session). **Executed locally: every CI
command that does not require Docker.** One blocking defect in the CI definition was found and fixed.

## 1. Workflows as configured

`ci.yml` — verification only, 4 jobs: `backend` (ruff, bandit, Phase 2/3 suite, backend suite with
coverage, pip-audit report-only), `postgres` (service container `postgres:16`, `alembic upgrade head`,
a Python assertion that `prediction_history` and `alembic_version` exist, then the 8 PostgreSQL
integration tests), `frontend` (`npm ci`, `tsc --noEmit`, vitest with junit output, production build,
`npm audit`), `docker` (`docker compose config`, backend image build, **frontend image build**, non-root
assertion).

`deploy-staging.yml` — manual dispatch only; build+push to GHCR; SSH deploy with migrations before
restart; three smoke checks. `deploy-production.yml` — `v*` tag or manual promotion; preflight
(model artefact, release docs); approval-gated `production` environment; records the previous image;
`pg_dump` before migrating; deploy; health/readiness/predict/explain smoke; automatic rollback to the
previous image on failure.

## 2. Defect found: CI could never have passed the docker job

```
$ ci.yml:  docker build -f frontend/Dockerfile -t sih26056-frontend:ci .
$ ls frontend/Dockerfile   →  (did not exist)
```

The `docker` job referenced a file that was never created, so the pipeline would have failed at that
step on its first run. Fixed by adding `frontend/Dockerfile` (multi-stage `node:22-alpine` build →
`nginx:1.27-alpine`, non-root, healthcheck) plus `frontend/nginx.conf` (SPA fallback, `/api` proxy,
cache headers, 64 KiB body cap).

## 3. Local execution of the CI commands (2026-11-16)

| CI step | Command | Result |
|---|---|---|
| Ruff | `ruff check backend qa` | ✅ All checks passed |
| Bandit | `bandit -r backend -x backend/tests -f txt` | ✅ High 0 · Medium 0 · Low 0 |
| Phase 2/3 regression | `pytest tests -q` | ✅ 69 passed |
| Backend suite | `pytest backend/tests -q` | ✅ **118 passed** (114 + 3 config tests + 1 additivity test) |
| PostgreSQL suite | `pytest backend/tests/test_postgres_integration.py` against real PG 16.2 | ✅ (part of the 118; Phase 6/7 recorded 8/8) |
| Alembic persistence | `alembic -c backend/alembic.ini upgrade head` + `to_regclass` assertion | ✅ `prediction_history` + `alembic_version = 0001_create_prediction_history` |
| TypeScript | `npx tsc --noEmit` | ✅ clean |
| Frontend tests | `npx vitest run` | ✅ 42 passed |
| Production build | `npm run build` | ✅ 1.3 MB `dist/` |
| Compose validation | `docker compose config` (dev + prod stacks) | ✅ both valid; both fail closed without required vars |
| Docker builds (3 steps) | `docker build …` | ⛔ **BLOCKED** — no container runtime (see `docker_host_verification.md`) |

Not executed anywhere yet: `pip-audit`/`npm audit` output review on a clean network (Phase 7 recorded
0 npm vulnerabilities and deferred the `pyarrow` advisory with a rationale), and every step of
`deploy-*.yml` past `build`.

## 4. Production workflow review (release-manager view)

| Requirement | Implemented | Note |
|---|---|---|
| Trigger from an approved tag | ✅ `push: tags: ["v*"]` | tag must be created deliberately |
| Environment approval | ✅ `environment: {name: production}` | requires reviewers configured in repo settings |
| Model artefact check | ✅ preflight fails without `models/phase3/best_model.joblib` | |
| Release documentation check | ✅ preflight requires `docs/phase_7/phase_7_final_report.md` | |
| Pre-deploy DB backup | ✅ `pg_dump -Fc` into `/srv/sih26056/backups/pre-deploy-<ts>.dump` | only works if the compose stack has a `db` service; with a managed DB this must instead hit `DATABASE_URL` (see below) |
| Safe migrations | ✅ `run --rm api alembic upgrade head` before `up -d` | migrations are **forward-only** |
| Smoke tests | ✅ readiness (30 × 5 s), `/health`, predict, explain | |
| Rollback | ✅ previous image re-deployed on failure | **application only** |
| DB rollback | ❌ not automatic | a migration is not reversed; restoring the pre-deploy dump is a manual, destructive step |

### Two edits the production workflow needs before its first real run

1. Point the compose commands at the production file:
   `docker compose -f deploy/docker-compose.prod.yml --env-file .env.production …`.
2. Replace the `docker compose exec -T db pg_dump` backup with a DSN backup, because production has no
   `db` container:
   `pg_dump --format=custom --dbname "$DATABASE_URL" > backups/pre-deploy-<ts>.dump`
   (run on the host with `PGPASSWORD` from the env file, or via `docker compose run --rm -e PGPASSWORD
   api pg_dump …`).

Neither edit is applied blindly here: both depend on the final host layout, and neither can be tested
without a host. They are recorded so the first deployment does not discover them under pressure.

## 5. What the user must do

1. Create the GitHub repository and push this branch.
2. Configure environments (`staging`, `production` with required reviewers) and the secrets/variables
   listed in `secrets_configuration_report.md`.
3. Confirm CI passes on the pushed commit — including the `docker` job, which will now find
   `frontend/Dockerfile`.
4. Dispatch `deploy-staging.yml`; production stays gated behind an approved `v*` tag.
