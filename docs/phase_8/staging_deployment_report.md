# Stage 6 — Staging Deployment

**Result: BLOCKED — no staging host exists.** Nothing was deployed; no URL is claimed.

## 1. Workflow inspection (`.github/workflows/deploy-staging.yml`)

| Aspect | Actual behaviour | Verdict |
|---|---|---|
| Trigger | `workflow_dispatch` only, optional `image_tag` input. No push trigger, no accidental deploys | ✅ sound |
| Concurrency | `deploy-staging` group, `cancel-in-progress: false` → deploys queue, never interrupt | ✅ |
| Permissions | `contents: read`, `packages: write` (least privilege for GHCR push) | ✅ |
| Precondition | fails if `models/phase3/best_model.joblib` is absent (the model is git-ignored by design) | ✅ |
| Build | buildx → `ghcr.io/<repo>-api:<sha or input>` with GHA cache | ✅ |
| Required secrets | `STAGING_HOST`, `STAGING_USER`, `STAGING_SSH_KEY`; variable `STAGING_URL` | ✅ present as fail-fast checks |
| SSH handling | key written to `~/.ssh/id_ed25519` with mode 600 at run time, `StrictHostKeyChecking=accept-new` | ✅ acceptable for first contact; pin the host key afterwards |
| Migration | `docker compose run --rm api alembic -c backend/alembic.ini upgrade head` **before** restart | ✅ correct order |
| Deploy | `docker compose pull api` → `up -d api` in `/srv/sih26056` | ✅ |
| Health checks | `curl -fsS $STAGING_URL/ready`, `/model-info` contains `"version"`, `/predict` returns `estimated_fare` | ✅ three meaningful checks (not just a 200 on `/`) |
| Rollback | **none for staging** (production tag is re-deployable by hand) | ⚠️ acceptable for staging, documented |
| Missing-secret behaviour | job fails with `::error::secret STAGING_HOST is not configured` + `Staging deployment is not configured for this repository.` | ✅ safe and understandable |

One mismatch to fix when the host exists: the workflow assumes the stack lives in `/srv/sih26056` with
a compose file that has an `api` service and a `db` service. The new production stack
(`deploy/docker-compose.prod.yml`) has `api`, `web`, `edge` and an **external** database, so the deploy
step must specify `-f deploy/docker-compose.prod.yml` and `--env-file .env.production` on the host.
Recommended edit (not applied, because it cannot be tested here):

```yaml
docker compose -f deploy/docker-compose.prod.yml --env-file .env.production pull api
docker compose -f deploy/docker-compose.prod.yml --env-file .env.production run --rm api \
  alembic -c backend/alembic.ini upgrade head
docker compose -f deploy/docker-compose.prod.yml --env-file .env.production up -d api web edge
```

## 2. Preconditions still missing

| # | Precondition | State |
|---|---|---|
| 1 | Docker-enabled host with SSH | ⛔ none provisioned |
| 2 | Managed PostgreSQL reachable from the host | ⛔ none provisioned |
| 3 | Hostname resolving to the host (for TLS) | ⛔ no domain |
| 4 | GitHub repository + `staging` environment + secrets | ⛔ no authenticated session |
| 5 | Model artefact present in the build context | ⚠️ `models/phase3/best_model.joblib` is git-ignored; must be provisioned before any image build succeeds |

## 3. What would be verified after a real deploy

Backend process running as non-root with 2 workers; frontend production bundle served with SPA
fallback; PostgreSQL reachable over TLS; `/ready` 200; `CORS_ORIGINS` equal to the deployed origin and
no `localhost` anywhere in the running configuration; `X-API-Key` enforced on `/api/v1/predictions`;
`/model-info` reporting `phase3-v1.0.0` (proving the real artefact loaded, not a stub); the public URL
copied from the deployment output — never invented.

## 4. Reproduce today (local staging-equivalent, already passing)

```bash
bash qa/start_staging.sh start     # PostgreSQL + 2 production uvicorn workers + built frontend
bash qa/start_staging.sh status
curl -fsS http://127.0.0.1:8100/ready
bash qa/start_staging.sh stop
```

This is explicitly **not** a staging deployment: it is one host, no DNS, no public ingress, and it is
labelled as such in `public_smoke_test_report.md`.
