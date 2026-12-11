# Final regression report (Phase J)

Date: 2026-11-24, after every change in this cycle. Commands were run from the repository root; each
exit status is the tested command's own, not a pipeline's.

## 1. Model integrity

```
sha256sum models/phase3/best_model.joblib
da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4
```

Identical to the handover baseline. No training, tuning or serialisation was performed.

## 2. Backend

```
PYTHONPATH=. ./.venv/Scripts/python.exe -m pytest backend/tests -q
→ 1 failed, 244 passed, 10 skipped, 56 warnings in 145.07s   (exit 1)
```

Only failure: `backend/tests/test_model_loading.py::test_model_info_has_no_paths_or_secrets` —
`any("Hyderabad" in w for w in body["known_weaknesses"])` is false because the Phase 3 bias CSVs are
absent and `/model-info` correctly publishes an empty weakness list. This is the **known, accepted
Option D** failure: the artefacts were not fabricated and the test was not edited, skipped or weakened.

The 10 skips are the PostgreSQL integration tests (`psycopg2` present, no server reachable). Same count
as baseline.

Warnings are `StarletteDeprecationWarning: 'HTTP_422_UNPROCESSABLE_ENTITY' is deprecated` from Starlette
internals plus per-module warnings; none are new code smells introduced here.

Wall time rose from 85.9 s to 145 s. Cause: the machine was also serving the E2E suite against the same
SQLite file; test outcomes are unchanged.

## 3. Frontend

```
cd frontend && npm run test:run   → Test Files 11 passed (11), Tests 64 passed (64), 36.89s (exit 0)
cd frontend && npm run typecheck  → tsc -b --noEmit, no output (exit 0)
cd frontend && npm run build      → ✓ built in 1.30s (exit 0)
```

Bundle (gzip): `index` 379.21 kB (123.76 kB), `ExplainPage` 374.74 kB (108.09 kB), `schema` 123.95 kB
(37.57 kB), `FareCalendarPage` 15.13 kB (4.75 kB). Same shape as before; no new chunk warnings.

## 4. End-to-end (real browser, real API)

```
cd qa && npx playwright test
→ 14 passed (1.5m)   (exit 0)
```

Both servers were probed immediately before the run: `/health` 200, SPA `/` 200. Every test also
asserts zero console errors, zero page errors, zero failed requests and zero 5xx during its journey.
Details and coverage gaps: `E2E_TEST_REPORT.md`.

## 5. Live service smoke (after all changes)

| Probe | Result |
| --- | --- |
| `GET /health` | 200, `model.status=ready`, `version_match=true`, `database.dialect=sqlite` |
| `GET /ready` | 200, `ready=true` |
| `GET /api/v1/notifications` | 200, `provider_status` shows email unavailable and no live observation source |
| `GET /openapi.json` | 28 paths (unchanged) |
| SPA `/` (Vite 5175) | 200 |

## 6. Deltas versus baseline

| Check | Baseline | Now | Verdict |
| --- | --- | --- | --- |
| Backend pass/skip/fail | 244 / 10 / 1 | 244 / 10 / 1 | unchanged (same known failure) |
| Frontend tests | 64 | 64 | unchanged |
| Typecheck | clean | clean | unchanged |
| Build | passed | passed | unchanged |
| Browser E2E | none existed | 14 passed | **added** |
| Model SHA-256 | `da384…bf6f4` | `da384…bf6f4` | unchanged |
| Migrations | head `0003` | head `0003` | unchanged |

No new failure, no newly skipped test, no weakened assertion. The only non-green check is the one that
was already failing and is documented as an accepted artefact gap.

## 7. What this regression does not prove

* PostgreSQL behaviour (no server) — 10 skips.
* Redis-backed rate limiting (no Redis).
* Email or observed-fare delivery (no provider, no SMTP).
* Docker/Compose/Caddy production path (no Docker, no host).
* Cross-browser rendering (Chromium only).
* Accessibility conformance (`qa/axe-scan.mjs` missing from the workspace).
