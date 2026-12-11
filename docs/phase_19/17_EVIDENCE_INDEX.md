# Phase 19 — Evidence Index

All evidence is under `artifacts/phase_19/`. Paths are relative to the repository root.

| Evidence | Claim it supports |
|---|---|
| `baseline/baseline.json` | Pre-change model size/hash, canonical prediction, explanation baseline and totals |
| `evidence/model_hash.txt` | Model SHA-256 after the phase |
| `evidence/prediction_explanation_verification.json` | 68 live checks: feature coverage, additivity, reconciliation, assistant determinism, leakage, batch, canonical values, benchmarks |
| `canonical_explanation_live.json` | Raw live `top_k=12` canonical response |
| `evidence/pytest_phase19.txt` | Dedicated backend suite: 35 passed |
| `backend_full_20261127_155521.log` | Full backend suite: 346 passed, 10 skipped, 1 pre-existing failure |
| `evidence/frontend_tests.log` | Frontend suite: 72 passed |
| `evidence/e2e_results_full.json` | Playwright JSON report for the 18-test full run |
| `evidence/benchmark_phase19.json` | Single/batch/predict latency samples |
| `evidence/bandit.txt` | Bandit: 0 findings |
| `evidence/npm-audit-prod.json` | npm production audit: 0 vulnerabilities |
| `evidence/pip-audit.json` | pip-audit: 8 upstream advisory entries in 3 packages |
| `evidence/environment.json` | Platform, interpreter, packages, model size/hash |
| `evidence/file_inventory.json` | Existence/size of every changed or new source file |
| `evidence/backup_inventory.json` | Every backup file and size |
| `evidence/checks_summary.json` | One-page summary of all suite outcomes |
| `backups/20261127_153551/` | Backups of modified pre-existing files |
| `api_run.log`, `vite_run.log` | API and Vite startup logs used for the E2E run |
| `scripts/verify_phase19.py` | Reproducible live verification script |
| `scripts/collect_evidence.py` | Reproducible evidence collector |
| `scripts/patch_frontend.py` | MSW wiring and CRLF normalisation |

## Reproduction

```bash
export PYTHONPATH="." PYTHONIOENCODING=utf-8
./.venv/Scripts/python.exe -m pytest backend/tests/test_phase19_explanations.py -q
./.venv/Scripts/python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8011

cd frontend && npm run typecheck && npm run test:run && npm run build
cd ../qa && npx playwright test

./.venv/Scripts/python.exe artifacts/phase_19/scripts/verify_phase19.py
```

## Evidence gaps

- No PostgreSQL/Redis/Docker/Caddy evidence: not installed.
- No peak-memory figure: `psutil` is not installed.
- No production/cloud evidence: not in scope and not performed.
- pip-audit advisories have no fix evidence because no dependency was upgraded in this phase.
