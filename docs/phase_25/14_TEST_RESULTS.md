# Phase 25 — Test Results

All commands were run on this machine in the active workspace. Nothing below is inferred.

## 1. Phase 25 backend tests

`backend/tests/test_phase25_reliability.py` and `backend/tests/test_phase25_reliability_api.py`

```
45 passed
```

Coverage: metric formulas (MAE/RMSE/median/P90/bias/over-under shares), evidence buckets at
29/30/99/100/499/500 rows, insufficient-evidence branch, bias ratio, interval arithmetic and
clamping, conformal coverage computation, leakage guard (width independent of test rows),
OOD detection for unknown airline/city/cabin/route, rare pair, numeric band, extreme numeric,
determinism, fallback branches, unsupported input, unknown route `404`, invalid dimension `422`,
missing-artifact `503`, schema round-trips, backward compatibility of `PredictionResponse`, and
model-hash immutability.

## 2. Full backend suite

```
PYTHONPATH=. PYTHONIOENCODING=utf-8 ./.venv/Scripts/python.exe -m pytest backend/tests -q -rs
515 passed, 14 skipped, 64 warnings in 218.73s
```

The 14 skips are all PostgreSQL integration tests (`TEST_POSTGRES_URL` unset, no PostgreSQL
server installed — an explicit Phase 25 restriction). No test was skipped, weakened or deleted
to make the phase pass.

Focused Phase 18/19/20/21/24 suites are included in the run above and remain green.

## 3. Ruff

```
ruff check backend/app/ml/reliability backend/app/services/reliability_service.py \
           backend/app/schemas/reliability.py backend/app/api/routes/reliability.py \
           backend/tests/test_phase25_reliability.py backend/tests/test_phase25_reliability_api.py \
           backend/scripts/phase25
All checks passed!
```

## 4. Frontend tests

```
cd frontend && npx vitest run
Test Files  17 passed (17)
     Tests  104 passed (104)
```

New in Phase 25: `src/pages/RouteReliabilityPage.test.tsx` (9 tests: overview cards, calibration
study, route table with small-sample labels, route details, search filter, HB disclosure,
no-probability language, mobile overflow guard, error state) and
`src/components/results/ReliabilityPanel.test.tsx` (4 tests: category+explanation rendering,
interval block, OOD/fallback warnings, hidden when reliability is null). `AppShell.test.tsx` was
updated for the 18th navigation entry.

## 5. TypeScript

```
cd frontend && npm run typecheck
tsc -b --noEmit   → clean
```

## 6. Production build

```
cd frontend && npm run build
✓ built in 801ms
```

## 7. Browser smoke tests

| Surface | Result |
| --- | --- |
| `/route-reliability` at 1440×900 | renders, 3 tables, 40 rows, no overflow, no console errors |
| `/route-reliability` at 390×844 | no page overflow, tables scroll inside containers |
| Route detail selection | works (Hyderabad-Bangalore loads its profile) |
| `/predict` → `/results` | benchmark prediction served, reliability panel shows HIGH with real evidence |
| Category badge | updated `AppShell` count only; no regression in other nav pages |

Screenshots in `artifacts/phase_25/evidence/frontend/`.

## 8. Playwright / E2E

**Not available.** The repository has no Playwright config, script, dependency entry or spec
file. Per the phase rules, E2E is reported as NOT AVAILABLE rather than claimed.

## 9. Evidence build verification

```
PYTHONPATH=. PYTHONIOENCODING=utf-8 ./.venv/Scripts/python.exe backend/scripts/phase25/run_phase25.py
{"status": "completed", "evidence_version": "phase25-v1.0.0", "elapsed_seconds": 44.46, ...}
```

Post-build checks: model hash matches, canonical fare ₹3,390.58, coverage 81.92 %, 30 routes,
4 weak, 8 segment dimensions with the recorded group counts.

## 10. Security checks

No SAST/DAST scanner is configured in the repository (`bandit`, `semgrep`, `pip-audit` absent
from scripts and CI). What was checked manually:

- no new secret, credential or external endpoint,
- no path parameter accepted by the API,
- no write path outside `artifacts/phase_25/` and `models/phase25/`,
- no absolute local path in API responses,
- read-only DB behaviour preserved.

This is reported as "no scanner configured; manual checks only", not as a clean security audit.
