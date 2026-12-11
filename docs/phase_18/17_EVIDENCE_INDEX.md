# Evidence index — `artifacts/phase_18/`

| Path | What it proves |
| --- | --- |
| `evidence/backend_smoke.txt` | Real CSV+XLSX upload → validate → predict → results → CSV/XLSX export, formula guard, rejection paths, canonical ₹3,390.58 |
| `evidence/pytest_phase18.txt` | 37 Phase 18 tests passed |
| `evidence/pytest_backend_full.txt` | 311 passed / 10 skipped / 1 pre-existing failure |
| `evidence/frontend_checks.txt` | typecheck, 68 tests, production build |
| `evidence/e2e_batch.txt` | 2 real-Chromium journeys passed |
| `evidence/e2e_results_full.json` | Full E2E run (16 passed) |
| `evidence/e2e_batch_results.png` | Results dashboard after a real prediction (captured by Playwright) |
| `evidence/benchmark_phase18.json` | Raw benchmark timings (10/100/500 rows, 5 repeats) |
| `evidence/bandit.txt` | 0 findings on new backend modules |
| `evidence/pip_audit.txt` | No known vulnerable dependencies |
| `evidence/npm_audit.txt` | 0 production vulnerabilities |
| `evidence/model_hash.txt` | Model byte-identical hash |
| `evidence/file_inventory.txt` | Sizes, hashes, CRLF/LF counts for every touched file |
| `evidence/backup_inventory.txt` | Pre-edit backups and their hashes |
| `evidence/environment.txt` | OS/interpreter/servers and what was unavailable |
| `backups/20261127_123436/` | Original copies of every edited existing file |

## Honest gaps
No PostgreSQL/Redis/Docker/Caddy evidence: those services are unavailable here and Phase 18 does not
use them. No multi-worker or load-test evidence. The one failing backend test is pre-existing and was
left unedited on purpose.
