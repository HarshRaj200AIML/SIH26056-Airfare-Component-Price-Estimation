# 16 — Remaining Risks

Ordered by exposure. Each item states what is unknown, why it matters, and the smallest action that
would close it. "Verified" below means executed in this workspace, not "believed".

## 1. PostgreSQL behaviour is entirely unverified — **highest**

Nothing about the production database engine has been executed: migrations, `timestamptz`, `NUMERIC`
scale, check constraints, foreign keys, advisory locking, concurrent migrations, connection failure and
backup/restore. The 10 integration tests skip. SQLite is not equivalent.

**Risk:** a production deploy could fail at the first migration, or enforce constraints differently,
with no prior evidence.

**Action:** run the exact commands in `04_POSTGRESQL_VERIFICATION.md` against a disposable
`postgres:16-alpine` on a machine with a container runtime; record exit codes and the final revision.

## 2. Rate limiting is per-process, not per-deployment

State is in memory. With N uvicorn workers the effective limit is N × `RATE_LIMIT_PER_MINUTE`, and a
restart resets every bucket. A determined abuser can also spread across route families (each has its
own bucket) and across API keys (there is no per-key quota).

**Risk:** the documented limit is not the enforced limit under any multi-worker deployment.

**Action:** implement the Redis limiter contract in `06_REDIS_READINESS.md` behind a
`RATE_LIMIT_BACKEND` setting, with the 7 planned tests; or pin the deployment to one worker and say so.

## 3. Proxy trust depends on operator configuration

`TRUSTED_PROXY_IPS` must be set to the real edge/web addresses. If it is left empty behind the proxy,
all clients share one bucket (degraded, not insecure). If it is widened to a large private range, any
container in that range could assert a client address.

**Risk:** misconfiguration degrades fairness or (rarely) trust scope. The application's own default is
safe, and wildcards are rejected at startup and by preflight.

**Action:** set the narrowest correct range on the host and run a two-client test through the real edge.

## 4. The production Compose/workflow path has never been executed

The Phase 17.1 fixes are statically validated (9 tests, YAML parse, `bash -n`). The pre-deploy backup,
image pull, migration, health gate and rollback have not run against a host.

**Risk:** an unanticipated host detail (volume mount, label naming, network, registry auth) fails the
first real deployment.

**Action:** dry-run the workflow against a disposable host with a throwaway database; confirm the dump
file, the running image tag, and a forced rollback.

Also open: **staging passes `IMAGE=` to a Compose file that is not in this repository**, so its
variable name cannot be established without guessing. The production variable is `API_IMAGE`.

## 5. Stale dependency lock; builds are only range-reproducible

`requirements.lock.txt` disagrees with the installed environment in four places (notably pandas 3.1.1
vs 2.3.3, SQLAlchemy 2.1.8 vs 2.0.58) and is consumed by no build. The Docker image installs bounded
ranges from `backend/requirements.txt`, so a rebuild can resolve differently.

**Risk:** two images built from the same commit may behave differently; the lock gives false confidence.

**Action:** produce a hashed runtime lock from a clean install and a separate training lock; add a CI
drift check (`09_DEPENDENCY_AND_ENVIRONMENT_AUDIT.md`).

## 6. Single shared API key — no tenancy, no rotation

A valid key reads every stored prediction and every alert. Ownership scopes are labels, not
authorisation. There is no lockout for failed key attempts (only the general per-IP limit), and rotation
requires an env change plus restart.

**Risk:** one leaked key exposes all history; no way to revoke a single client.

**Action:** per-client keys with scopes and an overlap window for rotation; throttle failed auth.

## 7. The accepted Phase 3 test failure persists

`test_model_info_has_no_paths_or_secrets` fails because `reports/phase3/bias_by_cabin.csv` and
`reports/phase3/error_by_route.csv` are missing and cannot be regenerated (training CSVs gone). The
assertion was not weakened.

**Risk:** the suite is permanently red, which trains people to ignore a failing test. The underlying
`/model-info` contract (no paths/secrets) is therefore asserted but not passing.

**Action:** restore or legitimately regenerate the Phase 3 reports; alternatively, split the assertion so
the "no paths/secrets" half is tested independently of the missing CSVs — a reviewed change, not a
silent one.

## 8. `npm audit` could not run this session

Registry endpoint error (exit 1). Phase 17 measured 0 vulnerabilities and no dependency changed since,
but the state is unverified now.

**Action:** re-run when the registry is reachable; consider `npm audit --json` in CI with a documented
policy for failures.

## 9. No metrics, tracing or alerting

Observability is structured logs plus `/health` and `/ready`. There is no counter for rate-limit
rejections, limiter backend errors, model load failures or 5xx rate, and nothing alerts on `/ready` 503.
`/health` deliberately returns 200 while degraded, so a load balancer must probe `/ready`.

**Action:** add Prometheus metrics and an alert on readiness; document the probe contract.

## 10. Frontend image runs without a `USER` directive

`frontend/Dockerfile` (nginx:1.27-alpine) has no unprivileged user, unlike the API image (uid 10001).
Not exercised (no Docker), carried from Phase 17.

**Action:** switch to an unprivileged nginx base or add `USER` after fixing port/permission needs.

## 11. Environment-dependent evidence

- Benchmark variance between two consecutive runs exceeded any Phase 17 → 17.1 difference
  (optimizer p50 1491 vs 3479 ms); the machine was shared with a browser and dev server.
- The TLS interception that blocked `pip-audit -r` in Phase 17 did not occur this session — the
  environment, not the project, changed.
- Cold SHAP was not re-measured this phase.

**Action:** re-measure on an idle machine, median of several runs, with a fixed CPU affinity.

## Not risks (verified, stated to prevent re-investigation)

- Model artefact integrity: hash unchanged, model loads, prediction deterministic.
- Unauthorised access to stored history: production refuses to boot without `API_KEY`; 401 paths tested.
- Spoofed `X-Forwarded-For` bypassing the limiter: tested and rejected in eight scenarios.
- Compose service references: statically validated; the `db` mismatch is gone.
- SQLite migration chain and a real backup/restore: executed successfully.
