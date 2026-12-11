# 02 — Critical Findings Remediation

Two findings were carried forward from Phase 17. Finding A is remediated here; Finding B is
remediated in code and specified in `03_PROXY_AND_RATE_LIMIT_SECURITY.md`.

## Finding A — production Compose/workflow mismatch

### Scope

Every Compose file, every deployment workflow, the host bootstrap, and every service, volume and
environment reference they make.

### Baseline (what was actually in the repository)

- `deploy/docker-compose.prod.yml` defines **`api`, `web`, `edge`** and no database service. Its own
  header states why: production reaches a managed/external PostgreSQL through `DATABASE_URL`.
- `.github/workflows/deploy-production.yml` ran
  `docker compose exec -T db pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"` in its pre-deploy backup
  step, against a `db` service that does not exist in that stack, using `POSTGRES_*` variables that
  are not set on the host either.
- The same workflow deployed with `TAG="…" docker compose …`, while the Compose file declares
  `image: ${API_IMAGE:?…}`. `TAG` is never read by Compose, so pull, migrate and recreate all kept
  the previous image while still reporting success.
- The rollback step used `IMAGE='…' docker compose up -d`, same defect.
- `deploy/bootstrap-host.sh` copied the manifest to `/srv/sih26056/` as `docker-compose.prod.yml`,
  but the documented start command is `cd $APP_DIR && docker compose …`, which only discovers
  `compose.yaml` / `compose.yml` / `docker-compose.yaml` / `docker-compose.yml`. There was no
  `docker-compose.yml` on the host.
- `deploy/docker-compose.local.yml` overrides only existing services, so it is consistent.
- `backend/docker-compose.yml` is the developer stack and does define `db` (`postgres:16-alpine`,
  named volume `pgdata`). It is not the production stack and was left untouched.

### Work performed

The intended architecture is unambiguous from the file headers, the workflow's own external-host
steps, and the absence of any production volume for PostgreSQL. Therefore no database service was
added and no persistence/volume semantics were changed. The corrections are:

1. **Backup step** (`.github/workflows/deploy-production.yml`) now:
   - finds the running api container by Compose labels (`com.docker.compose.project=sih26056-prod`,
     `…service=api`) instead of requiring a Compose service to exec into;
   - skips with an explicit message on the first deployment (no api container yet, so nothing to
     protect);
   - reads `DATABASE_URL` from that container with `docker exec … printenv`, converts the SQLAlchemy
     driver suffix (`postgresql+psycopg2:` → `postgresql:`, invalid in a libpq URI), and dumps with
     the `postgres:16-alpine` client image already used by the dev stack;
   - fails the job if the dump file is empty, so a migration can no longer proceed unbacked-up.
2. **Image selection**: deploy and rollback now set `API_IMAGE="${REGISTRY}/${IMAGE_NAME}:${IMAGE_TAG}"`
   and `API_IMAGE='${previous}'` respectively; `TAG`/`IMAGE` no longer appear in a Compose
   invocation.
3. **Host bootstrap**: the manifest is installed as `$APP_DIR/docker-compose.yml`; the printed next
   steps show the `API_IMAGE` requirement and use plain `docker compose`, matching what was installed.
4. **Regression check** (`backend/tests/test_phase17_1_deployment_config.py`, 9 tests): parses the
   Compose YAML and the workflows, extracts every `docker compose <subcommand> <service>` reference,
   and asserts every referenced service exists in a repository stack; pins that the production stack
   has exactly `api/web/edge` (so a future database service is a deliberate, reviewed change);
   asserts the workflow never execs into `db`, that `API_IMAGE` is supplied, that the old variable
   names are gone, and that the bootstrap installs a discoverable file name.

### Files modified

- `.github/workflows/deploy-production.yml` (backup step, deploy step, rollback step)
- `deploy/bootstrap-host.sh` (install name, next-step text, local-stack `API_IMAGE`, proxy guidance)
- `backend/tests/test_phase17_1_deployment_config.py` (new)

All three were backed up first: `artifacts/phase_17_1/backups/*.20261126T084559Z.bak`.

### Tests executed

| Command | Exit | Result |
|---|---|---|
| `python -c "yaml.safe_load(...)"` for 3 workflows + 3 Compose files | 0 | all parse |
| `bash -n deploy/bootstrap-host.sh` | 0 | syntax clean |
| `pytest backend/tests/test_phase17_1_deployment_config.py -q` | 0 | 9 passed |

### Exact results

`test_workflow_service_references_exist_in_the_repository_stacks[production/staging]` now finds only
`api`. Before the fix it found `db` and failed. `test_production_workflow_does_not_exec_into_a_database_service`
passes with `pg_dump`, `postgres:16-alpine` and `docker exec "$cid" printenv DATABASE_URL` present.

### Evidence

- `artifacts/phase_17_1/backups/deploy-production.yml.*.bak`, `bootstrap-host.sh.*.bak`
- `backend/tests/test_phase17_1_deployment_config.py`
- `artifacts/phase_17_1/logs/pytest_backend.txt`

### Limitations

- **Not tested against a live host.** No Docker daemon, no SSH target, no deployment workflow run.
  Everything above is static validation plus `bash -n`.
- The backup step assumes the api container is labelled by the Compose project name `sih26056-prod`
  (declared as `name:` in the manifest); a renamed project would skip the backup. That is a safe
  failure (it prints a message and continues to migrate) but is a residual risk.
- The `postgres:16-alpine` client image is referenced by tag, not digest.
- The staging workflow still passes `IMAGE=` to `docker compose`. The Compose file it runs against is
  **not in this repository**, so its intended variable name cannot be established; changing it would
  be a guess. Recorded as an open item in `16_REMAINING_RISKS.md`.

### Remaining work

Run the workflow against a disposable host (out of scope here) and confirm the dump file lands in
`/srv/sih26056/backups`, the new image tag is actually running, and a failed health check rolls back.
