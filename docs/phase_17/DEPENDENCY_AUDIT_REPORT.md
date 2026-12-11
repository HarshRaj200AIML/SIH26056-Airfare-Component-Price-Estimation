# Phase 17 — Dependency & Software Supply-Chain Audit

## Scope

Python (runtime, dev, lock) and Node (frontend, qa) dependencies: direct and transitive versions,
constraints, known vulnerabilities, deprecated packages, unnecessary packages, licence signals and
lockfile consistency. No package was upgraded.

## Scan tooling — what was actually available

| Tool | Status |
|---|---|
| `pip-audit` | **not installed** in the project venv → installed into a **throwaway** venv `artifacts/phase_17/venv_audit` (pip-audit 2.10.1) so the project environment stayed untouched |
| `bandit` | same throwaway venv (1.9.4) |
| `safety` | not installed, not used |
| `npm audit` | available (bundled with npm 11.20.0) |
| licence scanner | none available (`pip-licenses`, `license-checker` absent) |

## Python dependencies

### Declared surfaces

| File | Lines | Content |
|---|---:|---|
| `backend/requirements.txt` | 17 | runtime, **range** pins: `fastapi>=0.110,<1.0`, `uvicorn[standard]>=0.27,<1.0`, `pydantic>=2.6,<3.0`, `pydantic-settings>=2.2,<3.0`, `sqlalchemy>=2.0,<3.0`, `alembic>=1.13,<2.0`, `psycopg2-binary>=2.9,<3.0`, `joblib`, `numpy`, `pandas`, `scikit-learn`, `shap`, `PyYAML` |
| `requirements.lock.txt` | 56 | exact `==` pins for the Phase 3 environment (includes training-only packages: `catboost`, `black`, `matplotlib` deps such as `contourpy`, `fonttools`, `cycler`) |
| `requirements.txt` (root) | 37 | Phase 3 training/inference set, range pins |
| `backend/requirements-dev.txt` | — | test tooling |
| installed venv | 53 packages | what the tests actually ran against |

### Lockfile consistency — **finding (M)**

- The lock pins `fastapi==0.163.1`; the environment runs **0.165.0**. `pydantic` in the environment is
  2.14.3.
- `backend/Dockerfile` installs **`backend/requirements.txt` (ranges)**, not `requirements.lock.txt`:
  ```dockerfile
  COPY backend/requirements.txt /app/backend/requirements.txt
  RUN pip install --no-cache-dir -r /app/backend/requirements.txt
  ```
  So two builds a week apart can produce different images from the same commit. The lock file is not the
  build input; it is a Phase 3 record.
- Not fixed in Phase 17: switching the image to the lock would pin `fastapi 0.163.1` (a downgrade from
  the tested 0.165.0) and pull training-only packages into the runtime image. Choosing between "lock
  everything" and "range-pin the runtime" is a release-engineering decision that needs a reproducible-build
  test that cannot run without Docker.

### `pandera` collection error (pre-existing, unchanged)

`pytest tests` (the Phase 2/3 suite at repo root) fails at collection with
`ModuleNotFoundError: No module named 'pandera'`. `requirements.txt` declares `pandera>=0.19,<1.0` and the
lock pins 0.36.0, but it is not installed in `.venv` or `.venv312`. It was **not** installed in Phase 17
because it would pull a newer `pydantic`/`pydantic-core` combination into the environment that the frozen
Phase 3 pipeline depends on. Documented as a known environment gap; `backend/tests` (the API suite) is
unaffected.

### Vulnerability scan

```text
pip-audit --path .venv/Lib/site-packages
→ No known vulnerabilities found          exit 0
```

```text
pip-audit -r backend/requirements.txt --no-deps
→ SSLError: certificate verify failed: self-signed certificate in certificate chain (pypi.org)
  exit 1
```

The second form (resolve-from-PyPI) is **blocked by TLS interception on this host**, not by a finding.
Only the installed-environment audit is valid evidence. The range-pinned requirements could resolve to
versions newer than the audited set on a different machine — that is exactly the reproducibility gap
above.

### Bandit (code, not packages)

`bandit -r backend/app` → before fixes: 1 high (`B324` SHA-1) + 1 low (`B101` assert); after the two
Phase 17 fixes: **0 issues** (`artifacts/phase_17/logs/bandit_backend_after.txt`).

## Node dependencies

| Surface | Top-level | Notes |
|---|---|---|
| `frontend` | 12 dependencies + 13 devDependencies (27 entries at depth 0) | React 19.3, react-router 7.18, axios 1.21, react-hook-form 7.92, zod 4.6, recharts 3.10, tailwind 4.3, vite 8.3, vitest 5.1, typescript 5.9 |
| `qa` | 0 dependencies + 2 devDependencies | Playwright only |

```text
npm audit (frontend, all deps)  → {"info":0,"low":0,"moderate":0,"high":0,"critical":0,"total":0}
npm audit (qa)                  → {"info":0,"low":0,"moderate":0,"high":0,"critical":0,"total":0}
```

Both lockfiles (`package-lock.json`) are present and were used by `npm ci`; the post-`npm ci` installs
reported 0 vulnerabilities.

### Unnecessary / heavy dependencies

| Package | Assessment |
|---|---|
| `recharts` | used by the charts (fare calendar, explainability); route-split, so it does not affect first paint |
| `@fontsource-variable/inter` | self-hosted font, avoids a third-party CDN request (a privacy win) |
| `msw` (dev) | test-only mock server; not in the production bundle |
| `zod` + `@hookform/resolvers` | form validation; consistent with `react-hook-form` |

No dependency was found that is unused.

## Container base images — **finding (M)**

```text
backend/Dockerfile:3   FROM python:3.12-slim AS runtime
frontend/Dockerfile:7  FROM node:22-alpine AS build
frontend/Dockerfile:18 FROM nginx:1.27-alpine AS runtime
```

Tags, not digests: `python:3.12-slim` and `nginx:1.27-alpine` are mutable. A rebuild can silently pick up
a different patch level. Recommendation for a deployment phase: pin by digest
(`FROM python:3.12-slim@sha256:…`) and add a base-image refresh job. Not changed here because no image can
be built or verified without Docker.

## Licence posture

No licence scanner is installed, so no compatibility claim is made. Manually visible: all pinned runtime
packages are permissively licensed (MIT/BSD/Apache-2.0) as recorded in their metadata; the dataset is CC0
per the API's `license_info`. This is an observation, not a scan result.

## Changes made

**None to dependencies.** No package was added, removed or upgraded in the project environments. The two
scanners live in a throwaway venv.

## Tests after the audit

| Check | Result |
|---|---|
| Full backend suite | 248 passed, 10 skipped, 1 failed (accepted), exit 1 |
| Frontend unit | 64/64, exit 0 |
| Typecheck / build | exit 0 / exit 0 |
| E2E | 14/14, exit 0 |

Nothing was upgraded, so no upgrade regression test was required.

## Limitations

- Requirements-file audit blocked by TLS interception; only the installed environment was audited.
- No licence scan, no SBOM generated, no image scan (no images, no Docker).
- Lockfile drift between `requirements.lock.txt` and both the venv and the Docker image build is real and
  documented, not resolved.

## Remaining work

Pick one reproducibility strategy (digest-pinned images + a lock that matches them), generate an SBOM
(`pip-audit --format cyclonedx`), and re-run `pip-audit -r` on a network without TLS interception.
