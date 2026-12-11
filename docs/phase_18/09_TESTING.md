# Testing

## Commands
```bash
# backend
PYTHONPATH=. ./.venv/Scripts/python.exe -m pytest backend/tests/test_phase18_batch.py -q
PYTHONPATH=. ./.venv/Scripts/python.exe -m pytest backend/tests -q

# frontend
cd frontend && npm run typecheck && npm run test:run && npm run build

# browser (needs API :8011 and Vite :5175)
cd qa && npx playwright test e2e/batch.spec.ts
```

## Results (this run)
| Suite | Result |
| --- | --- |
| Phase 18 backend | **37 passed** |
| Full backend | **311 passed, 10 skipped, 1 failed** (pre-existing `test_model_loading.py::test_model_info_has_no_paths_or_secrets`; missing `reports/phase3/*.csv`, untouched) |
| Frontend | **69 passed** (12 files; 64 baseline + 5 new) |
| Typecheck | 0 errors |
| Production build | success |
| E2E batch | **2 passed** (real API, real Chromium) |
| Full E2E | **16 passed** (14 baseline + 2 new) |
| Bandit (new modules) | 0 findings |
| pip-audit | no known vulnerabilities |
| npm audit (prod) | 0 vulnerabilities |
| Backend smoke | exit 0 (CSV+XLSX upload → predict → results → CSV/XLSX export → formula guard → rejection paths) |

## Coverage highlights
Parity with `/predict` (exact canonical fare/interval), row order and stable numbers, every rejection
code, configured limits, alias/minutes mapping, override rejection of fare columns, idempotent
prediction, time-limit handling, actual-fare evaluation, search/pagination/sort allowlist,
distribution from real values only, CSV/XLSX formula guarding, XLSX sheets and metadata, owner
scoping and deletion, one-message 404s, delimiter sniffing, MIME-secondary behaviour.

## Not covered / not runnable here
PostgreSQL-backed history during the batch flow (not used by this feature), Redis/Celery (not used),
Docker/Caddy (unavailable), multi-worker behaviour (single process only), `.xls` support (intentionally
absent), and very large files beyond the configured caps.
