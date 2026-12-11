# Phase 20 — Security and Dependency Audit

## Results

| Check | Command | Result |
|---|---|---|
| Bandit (backend app) | `python -m bandit -q -r backend/app` | **0 findings** (exit 0, empty report) |
| npm audit (production) | `npm audit --omit=dev --json` | **0 vulnerabilities** (info/low/moderate/high/critical = 0) |
| pip-audit (requirements) | `python -m pip_audit -r requirements.txt --format json` | **8 advisory entries in 3 packages** (exit 1) |
| Phase 20 secret/path test | `pytest backend/tests/test_phase20_optimization.py::test_no_path_or_secret_leakage` | **passed** |
| API error handling | dedicated test and full suite | **passed** (unknown category → 422, missing field → 422) |

Bandit and pip-audit were not present in the venv. They were installed locally as audit-only tools
with `pip install bandit pip-audit`; **no project requirements or lockfiles were changed**.

## pip-audit details

The eight entries are the same pre-existing upstream advisories recorded in Phase 19:

| Package | Version | Advisory | Fix |
|---|---|---|---|
| pyarrow | 21.0.0 | PYSEC-2026-113 (CVE-2026-25087), reported twice | 23.0.1 |
| pytest | 8.4.2 | PYSEC-2026-1845 (CVE-2025-71176), reported twice | 9.0.3 |
| black | 25.12.0 | PYSEC-2026-2121 (CVE-2026-32274), twice | 26.3.1 |
| black | 25.12.0 | PYSEC-2026-2120 (CVE-2026-31900) | 26.3.0 |
| black | 25.12.0 | CVE-2026-114134 | 26.10.1 |

Assessment:

- **pyarrow** is pinned in `requirements.txt` but is **not installed** in the active venv (Phase 20 used
  pickle because no parquet engine is available). The advisory is in Arrow C++ IPC file pre-buffering,
  which this project does not use. It is not on an active runtime path.
- **pytest** is a test-only dependency. The advisory concerns a UNIX `/tmp/pytest-of-{user}` directory
  pattern; this workspace runs on Windows and does not expose pytest to application users.
- **black** is a development formatter. The advisories concern its GitHub Action/cache handling, not
  the FastAPI runtime.

No dependency was upgraded during Phase 20. The advisories remain open and are reported, not
suppressed.

## Secret and path hygiene

- Candidate metadata contains only relative artifact paths, parameter names and metrics.
- No API key, password, token or database URL is written into Phase 20 artifacts.
- `test_no_path_or_secret_leakage` scans candidate metadata for absolute Windows paths, PostgreSQL
  URLs, password/secret/api_key strings, and scans `/model-info` for paths/secrets; it passes.
- No secret was printed in reports or logs.
- The backups contain only model files and metadata, not environment files.

## Application security posture

- No new endpoint, auth flow, database table or external service was added.
- The active model path and API version are unchanged.
- Phase 18 validation and Phase 19 explanation error handling remain intact.
- Batch and prediction inputs continue to use the existing Pydantic validation; unknown categories
  return a structured 422.
- No deployment, public URL, TLS, cloud credential or paid service was used.

## Environment limitations

- PostgreSQL, Redis, Docker and Caddy are unavailable. Their tests are skipped by existing guards and
  are **not claimed as passing**.
- No penetration test, load test or container scan was performed.
- Bandit covers `backend/app` only; it does not cover notebooks, scripts or the frontend.
- npm audit covers production dependencies only; dev-tool advisories are out of scope.
