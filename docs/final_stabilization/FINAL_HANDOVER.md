# Final stabilization — handover

**Cycle date:** 2026-11-24
**Workspace:** `C:/Users/harsh/.freebuff/worktrees/25f26004/1994606e75b1bcfd744d51b36209f5f339c8c465e7765f33`
**Status: COMPLETE WITH LIMITATIONS.**

Nothing was rebuilt, no feature was added, no model, dataset, migration or database was modified, no test
was changed to pass, and nothing was deployed or published. Every claim below is backed by a command in
this cycle or by a file in the repository; the limitations section lists what is *not* proven.

## 1. Status per phase

| Phase | Scope | Result |
| --- | --- | --- |
| A | Baseline audit | done — `BASELINE_AUDIT.md` |
| B | Phase 3 artefact gap verification | done — gap confirmed, Option D upheld, **not** fabricated |
| C | PostgreSQL / migrations | **blocked by environment** — 10 skips, documented |
| D | Playwright E2E | done — 14/14 passed on the real stack |
| E | Optimizer performance | measured; **no code change** (bottleneck documented) |
| F | Security / multi-tenant | audited, findings documented, no weakening |
| G | Alerts / providers | verified against the live API; email + observed fares inactive |
| H | Environment / deployment | audited; current templates added; prod path unexecuted |
| I | Scientific validity | documented with held-out numbers and explicit non-claims |
| J | Full regression | backend 244/10/1, frontend 64, typecheck/build clean, E2E 14/14 |
| K | Documentation | this folder (9 documents) |

## 2. What was actually changed

### Created

| Path | Why |
| --- | --- |
| `docs/final_stabilization/BASELINE_AUDIT.md` | Phase A |
| `docs/final_stabilization/E2E_TEST_REPORT.md` | Phase D |
| `docs/final_stabilization/OPTIMIZATION_REPORT.md` | Phase E |
| `docs/final_stabilization/SECURITY_READINESS_REPORT.md` | Phase F |
| `docs/final_stabilization/PROVIDER_AND_ALERT_READINESS.md` | Phase G |
| `docs/final_stabilization/ENVIRONMENT_AND_DEPLOYMENT_AUDIT.md` | Phase H |
| `docs/final_stabilization/SCIENTIFIC_VALIDITY_REPORT.md` | Phase I |
| `docs/final_stabilization/FINAL_REGRESSION_REPORT.md` | Phase J |
| `docs/final_stabilization/FINAL_HANDOVER.md` | Phase K (this file) |
| `.env.local.example` | current local env contract (verified against `Settings`) |
| `qa/playwright.config.ts`, `qa/e2e/fixtures.ts`, `qa/e2e/journeys.spec.ts`, `qa/e2e/responsive.spec.ts` | the E2E suite that did not exist |
| `artifacts/final_stabilization/bench_route_optimizer.py` | reproducible latency + cProfile evidence |
| `artifacts/backups/2026-11-24-final-stabilization/.env.example` | backup taken before editing |

### Modified (backed up first)

| Path | Change |
| --- | --- |
| `.env.example` | six comment lines prepended marking it historical and pointing to the current templates; **no variable changed**, `diff` confirms only additions |

### Generated, not source

`qa/node_modules/` (from `npm ci`), `qa/test-results/` (Playwright traces/screenshots), `frontend/dist/`
(build output). None are committed artefacts and all are reproducible.

### Untouched on purpose

`models/phase3/*` (SHA-256 verified `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4`),
`data/*`, `backend/app/**`, `frontend/src/**`, `backend/tests/**`, `backend/alembic/**`, all earlier
`docs/**`, `deploy/**`, `artifacts/dev_ui.db` (schema unchanged; the E2E run added ordinary rows).

## 3. Backups

| Backup | Contents |
| --- | --- |
| `artifacts/backups/2026-11-24/` | earlier pass (unchanged) |
| `artifacts/backups/2026-11-24-option-d/` | earlier pass (unchanged) |
| `artifacts/backups/2026-11-24-final-stabilization/.env.example` | pre-edit copy, SHA-256 `dad83d0b9662e550d232964788dc0c924a2706c11d468dde62be88ae968b25a7` |

Restore = copy the backup back over the file. It is the only pre-existing file this cycle edited.

## 4. Backend result

244 passed, 10 skipped, **1 failed** (145.07 s). The failure is the same Phase 3 assertion
(`test_model_info_has_no_paths_or_secrets`) caused by the two absent bias CSVs. Not fixed, not skipped,
not weakened — Option D stands. The 10 skips are PostgreSQL tests (no server).

## 5. Frontend result

11 files / 64 tests passed (36.89 s), `tsc -b --noEmit` clean, production build clean in 1.30 s
(largest chunk `index` 379.21 kB / 123.76 kB gzip).

## 6. E2E result

14/14 passed in 1.5 min against the real Vite dev server and the real FastAPI service: 11 desktop
journeys (predict → results → explain, validation, history, advice, fare calendar, route optimizer,
anomaly, alert lifecycle, eco, model/status, 13-link navigation with reload) plus tablet and mobile
layout/navigation/form checks. Every test fails on any console error, page error, failed request or 5xx.

## 7. PostgreSQL result

**Not verified.** No `postgres`/`psql`/`pg_ctl`/`pg_isready` binary, nothing listening on 5432, no Docker,
no WSL service. Development runs on SQLite with Alembic head `0003_phase12_16_integration`; the migration
chain and the PostgreSQL-specific types were reviewed but not executed. 10 integration tests skip.
No PostgreSQL claim is made anywhere in this handover.

## 8. Performance

| Candidates | p50 | p95 |
| --- | ---: | ---: |
| 5 | 601.5 ms | 2,862.9 ms (cold start only) |
| 10 (default 2 airlines) | 1,207.9 ms | — |
| 20 | 2,366.5 ms | — |
| 30 | 3,468.6 ms | 3,671.9 ms |

cProfile on 30 candidates: 54 `_estimate` calls = 54 `pipeline.predict` calls (8.09 s cumulative),
`build_features` 3.35 s, one-hot transform 1.68 s. No duplicate feature rows exist, so no cache was
added. **No optimization shipped** — the only remaining win (batched inference) would change the shared
model-serving path; the safe follow-up plan is written in `OPTIMIZATION_REPORT.md`.

## 9. Security findings

Verified: API-key dependency with constant-time compare, production fail-closed on a blank key, 32 KB
body limit, per-IP sliding-window rate limit, explicit CORS allow-list without credentials, typed error
bodies with no tracebacks, key never stored (owner scope is a SHA-256 hash), parameterised SQL.
Open: **no user accounts / not multi-tenant** (single shared-key workspace), **in-process rate limit**
(multiplies per worker, Redis unavailable), no app-level security headers (they exist only in the
unexecuted `deploy/Caddyfile`), public `/docs`, no CVE scan this cycle (`pip-audit`/`bandit` not
installed). Details: `SECURITY_READINESS_REPORT.md`.

## 10. Model checksum

```
models/phase3/best_model.joblib
SHA-256 da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4
```

Unchanged from the initial baseline and from the end of the regression run.

## 11. Provider status

`in_app` available and delivering; `email` unavailable/`configured:false` (`skipped`, never reported as
sent); `live_observation_source.available:false`, so observed-fare alerts cannot fire. No credential was
invented and no external message was sent. Activation steps for email are listed in
`PROVIDER_AND_ALERT_READINESS.md`.

## 12. Limitations register

1. Phase 3 bias/error CSVs missing → `/model-info` returns empty `known_weaknesses` → one failing test
   (accepted Option D).
2. PostgreSQL unverified (10 skips).
3. Redis / shared rate-limit store unavailable.
4. No fare-observation provider → observed-fare alerts inactive.
5. Email delivery disabled (no SMTP).
6. Single shared-key ownership, no accounts, history is global.
7. Docker/Caddy/Compose production path and TLS unexecuted.
8. No departure date in the corpus: no calendar pricing, no trend forecast; "wait" advice is a
   `days_left` counterfactual.
9. Emissions are a planning-grade approximation (`eco-2024-v1`), not certified.
10. Anomaly score is residual-based, explicitly not fraud detection.
11. Optimizer latency 1.2 s (10 candidates) to 3.5 s (30 candidates); no optimization shipped.
12. Browser coverage is Chromium only; no axe run (`qa/axe-scan.mjs` absent from the worktree).
13. `.env` has no `API_KEY`, so the dev service is open on loopback only.
14. Installed venv carries a locally copied `pydantic_core`; recreate from `requirements.lock.txt` for a
    reproducible release.

## 13. Local demo readiness

**Ready.** With `./.venv` active: start uvicorn on `127.0.0.1:8011`, `npm run dev` in `frontend/` on
`5175`, open `http://127.0.0.1:5175`. All 15 routes work, `dev_ui.db` is at migration head, the model
loads in ~1.45 s, `/health` and `/ready` are green, and the 14 E2E journeys pass against exactly that
stack. No external service or credential is required.

## 14. Production readiness

**Not ready, and not claimed.** Blockers before any public deployment: a real PostgreSQL instance and a
migration run there; `ENVIRONMENT=production` plus a strong `API_KEY` (the app refuses to start
otherwise); restricted `CORS_ORIGINS`; TLS and security headers via the provided Caddy config; a shared
rate-limit store for multiple workers; a first container build and smoke test; and an identity model if
per-user data is wanted. Email and observed-fare alerts remain product decisions with external
dependencies.

## 15. Next actions (ordered)

1. Run `pytest backend/tests` against a real PostgreSQL 16 (expect the 10 skips to become passes).
2. Build `deploy/docker-compose.prod.yml` and boot it behind Caddy on a staging host; verify TLS, HSTS,
   CSP, `/health`, `/ready` and the auth-less 401 behaviour with `API_KEY` set.
3. Decide on the Phase 3 artefact gap: regenerate the CSVs from the existing model and diagnostics, or
   relax that single assertion with a documented decision — do not fabricate data.
4. If alerting matters, wire a real SMTP transport and (only with a licence) a fare-observation source.
5. Optionally implement batched leg inference behind a bit-identical output check, then re-benchmark.
6. Restore the missing `qa/axe-scan.mjs` or delete the `axe` script so `npm run axe` does not mislead.

## 16. Honest summary

The system is a coherent, well-tested local demonstrator: real model, real API, real database schema, 14
green browser journeys, honest limitation copy in the UI, an unchanged model checksum, and a documented
failure that was neither hidden nor patched away. It is **not** production-ready and the reports say so
in every place it matters.
