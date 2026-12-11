# 09 — Dependency and Environment Audit

## Scope

Source-of-truth dependency manifests, the lock file, the Docker install path, the Node manifests, and
environment templates — and whether a build is reproducible.

## Baseline

Phase 17 noted: lock file pins `fastapi==0.163.1`, the venv has `0.165.0`, and the Dockerfile installs
version *ranges* from `backend/requirements.txt` rather than the lock.

## Work performed

1. Read every manifest: `backend/requirements.txt`, `backend/requirements-dev.txt`,
   `requirements.lock.txt`, root `requirements.txt`, `backend/Dockerfile`, `frontend/package.json`,
   `qa/` config, and the CI workflow.
2. Measured installed versions and compared them with the lock.

### Installed vs locked

| Package | `requirements.lock.txt` | Installed in `.venv` | Status |
|---|---|---|---|
| fastapi | 0.163.1 | 0.165.0 | **DRIFT** |
| uvicorn | 0.54.0 | 0.54.0 | match |
| pydantic | 2.14.3 | 2.14.3 | match |
| pydantic-settings | 2.16.3 | 2.16.3 | match |
| sqlalchemy | 2.1.8 | 2.0.58 | **DRIFT** |
| alembic | 1.20.1 | 1.20.1 | match |
| psycopg2-binary | 2.9.13 | 2.9.13 | match |
| joblib | 1.6.0 | 1.6.0 | match |
| numpy | 2.5.4 | 2.5.5 | **DRIFT** |
| pandas | 3.1.1 | 2.3.3 | **DRIFT** |
| scikit-learn | 1.9.1 | 1.9.1 | match |
| shap | 0.54.1 | 0.54.1 | match |
| PyYAML | 6.0.3 | 6.0.3 | match |
| starlette | not listed | 1.10.0 | not locked (transitive of fastapi) |

### What is actually the source of truth

- **Runtime (image and venv):** `backend/requirements.txt` — bounded ranges
  (`fastapi>=0.110,<1.0`, `sqlalchemy>=2.0,<3.0`, …). `backend/Dockerfile` installs exactly that file.
- **`requirements.lock.txt`:** a full-environment snapshot including training-only packages
  (`catboost`, `lightgbm`, `matplotlib`, `black`, `jinja2`, `PyYAML`), 56 lines. It is **not** used by
  the Dockerfile and does not describe the current venv.
- **Root `requirements.txt`:** Phase 2 data-engineering environment (adds `pyarrow`, `pandera`,
  `seaborn`, `plotly`, …). Unrelated to the API image.
- **Node:** `frontend/package.json` + `package-lock.json`, `qa/package.json`, installed trees
  unchanged in this phase.

## Findings

1. The lock file is **stale/inaccurate** relative to the running environment and is not consumed by
   any build. Its four drifts include a minor SQLAlchemy version and a **major** pandas version
   (3.1.1 vs 2.3.3), which would change behaviour if it were ever used to install.
2. As a result, image builds are reproducible only within the declared ranges — a rebuild today and
   in six months can install different versions. This is a genuine reproducibility weakness.
3. No dependency was installed, upgraded, downgraded or removed in Phase 17.1, so the frozen Phase 3
   inference stack (`scikit-learn 1.9.1`, `shap 0.54.1`, `joblib 1.6.0`) is untouched and the model
   hash is unchanged.

## Decision — deferred, with reason

Regenerating `requirements.lock.txt` from this venv was **rejected**: the lock's purpose is to
describe a reproducible environment, and fabricating one from an environment that is already drifted
(and cannot re-run the Phase 3 training pipeline because its CSVs are missing) would produce a second
inaccurate artefact. Pointing the Dockerfile at the lock was also rejected: it would install the whole
training stack into the runtime image (including `catboost`, `lightgbm`, `matplotlib`, `black`),
increase the attack surface, and pin `fastapi 0.163.1`, which is **not** the version the test suite
ran against. Both would be unverifiable without a Docker build, which is not permitted here.

Recorded instead as an explicit, prioritised item in `16_REMAINING_RISKS.md` with a recommended path:
build the image from a hashed lock produced by a clean `pip install -r backend/requirements.txt` in a
disposable environment, keep a separate `requirements-train.lock.txt` for the Phase 3 stack, and add a
CI job that fails when the two disagree.

## Environment consistency

| Item | Result |
|---|---|
| `backend/.env.example` vs `Settings` | Consistent; all documented keys are read (plus deployment-only `POSTGRES_*`, `API_PORT`). `EXPOSE_API_DOCS` (Phase 17) and `TRUSTED_PROXY_IPS` (this phase) documented. |
| `deploy/.env.production.example` vs preflight | Consistent; `EXPOSE_API_DOCS` and `TRUSTED_PROXY_IPS` present. Values were not read. |
| Preflight name list vs `Settings` | Consistent — `TRUSTED_PROXY_IPS` added to `KNOWN` this phase; unknown names warn. |
| Compose env names vs `Settings` | `ENVIRONMENT`, `LOG_*`, `PERSISTENCE_ENABLED`, `CORS_ORIGINS` all consumed. `API_IMAGE` is Compose-level only. |
| CI install path | `.github/workflows/ci.yml` installs the **root** `requirements.txt` (Phase 2/3 environment), then runs `pytest tests` and `pytest backend/tests`; it does not install `backend/requirements.txt`. Not changed this phase. |
| TLS to package index | Working this session for `pip-audit`, so the earlier interception is environmental. |

## Files modified

- `backend/.env.example`, `deploy/.env.production.example` — `TRUSTED_PROXY_IPS` documented.
- `deploy/scripts/preflight_production_env.py` — `TRUSTED_PROXY_IPS` in `KNOWN` + validation.
- No dependency manifest or lock was changed.

## Tests executed

| Command | Exit | Result |
|---|---|---|
| `pip-audit --path .venv/Lib/site-packages` | 0 | no known vulnerabilities |
| `pip-audit -r backend/requirements.txt` | 0 | no known vulnerabilities (resolves this session) |
| `pytest backend/tests` | 1 | 274 passed / 10 skipped / 1 accepted failure on the installed set |
| `npm run test:run` (frontend) | 0 | 64 passed |

## Evidence

- `artifacts/phase_17_1/logs/dependency_consistency.txt` — the table above, generated from
  `importlib.metadata` and the lock.
- `artifacts/phase_17_1/logs/pip_audit_after.txt`, `pip_audit_requirements.txt`
- `backend/Dockerfile`, `backend/requirements.txt`, `requirements.lock.txt`

## Limitations

- No clean-environment install was performed (it would need a disposable venv and a network install;
  not needed to answer the question, and it would not change the conclusion that the lock is stale).
- No Docker build was executed, so the image's resolved versions are unknown.
- `npm ci` reproducibility was not re-verified; the lock files were not modified.

## Remaining work

Produce a hashed, image-specific lock; split training and runtime locks; add a CI drift check; rebuild
the lock when the Phase 3 artefacts can be regenerated.
