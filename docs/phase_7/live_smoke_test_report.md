# Phase 7 — Live Smoke Test

**Environment tested:** production-mode deployment on this host — PostgreSQL 16.2 on `:5433`,
`uvicorn --workers 2` on `:8100` (`ENVIRONMENT=production`, `LOG_JSON=true`, `API_KEY` enabled), and the
**production frontend build** served on `:3000` with SPA fallback and a same-origin `/api` proxy.
Public URL: `https://pv-48c703b46fb3-950e4d4c-d565-4de3-b361-b4c8f680e093.style.dev` (platform TLS).
**Timestamp:** 2026-11-16, 05:25–05:45 UTC. **Browser:** Chromium (Cloud).

> A public cloud deployment was **not** performed: no provider account/credentials and no Docker daemon
> (see `docker_runtime_report.md`). This smoke run is against the verified equivalent runtime, not a
> vendor-hosted staging URL. That distinction is the main reason the release decision is
> **DEPLOYMENT BLOCKED** rather than READY FOR STAGING.

## 1. Results

| # | Test | Result |
|---|---|---|
| 1 | Open live frontend | ✅ 200, production bundle (`/assets/index-*.js`), title correct |
| 2 | Dashboard loads | ✅ h1 "Airfare estimation overview", model badge, "API online" |
| 3 | Model info | ✅ `/api/v1/model-info` values rendered (MAE ₹2,613.28, R² 0.9531) |
| 4 | Valid prediction | ✅ `POST /api/v1/predict` **200**, request id `a2a443ce…`, fare **₹3,390.58** |
| 5 | Result rendering | ✅ same fare as API, route/airline/cabin echo correct |
| 6 | Prediction interval | ✅ **₹1,519 – ₹5,262**, 80 % target, 81.92 % measured coverage, disclaimer present |
| 7 | SHAP explanation | ✅ `POST /predict/explain` 200, 12 contributions, 12 chart bars |
| 8 | Additivity | ✅ `₹21,047.50 + ₹27,250.60 − ₹16,154.66 = ₹32,143.44 ✓` (Business input) |
| 9 | Save prediction | ✅ `persisted: true` in the response |
| 10 | History page | ✅ rows listed (`1–5 of 5 records` at capture time) with the shared key |
| 11 | Retrieve record | ✅ detail drawer opens from a row/deep link |
| 12 | Invalid input | ✅ blocked client-side ("Select an airline…"), stays on `/predict` |
| 13 | Backend-unavailable behaviour | ✅ verified in Phase 6 against a real stopped backend (offline banner, retry); not repeated here to avoid mutating the staging host |
| 14 | Mobile layout | ✅ 390×844, `scrollWidth − clientWidth = 0` px |
| 15 | Browser console | ✅ **0 errors** in the final smoke run (an early 401 appeared before the API key was placed in `localStorage`; expected, since history requires the key) |
| 16 | HTTPS | ✅ `location.protocol === 'https:'`, no mixed content, API calls same-origin |
| 17 | Unknown route | ✅ in-app 404 page ("Page not found") |
| 18 | Status page | ✅ health `ok`, readiness `ready`, database `postgresql` |

Business-class check (independent input): Mumbai→Delhi, Vistara, Business, 7 days → **₹32,143.45**,
`persisted: true` — the wider Business interval is visible in the UI, consistent with the documented
model weakness.

## 2. Timings observed

| Measurement | Value | Note |
|---|---|---|
| Server-side `POST /predict` (first request after restart) | `duration_ms=113.41` | includes cold cache/DB pool warm-up |
| Browser round trip for that submit | ≈ 1,430 ms | includes click → navigation → render |
| Steady-state prediction latency | p50 **35 ms** (Phase 6 load test) | comparable configuration |
| Explanation | ≈ 140 ms median (Phase 6) | matches this run's ~150 ms |

## 3. Failed requests

| Request | Status | Expected? |
|---|---|---|
| `GET /api/v1/predictions?limit=5` on first dashboard load | 401 | **Yes** — key not yet in `localStorage`; after the key was set, 200 with rows |
| Everything else | 200 | — |

No 5xx responses occurred during the smoke run.

## 4. Evidence

- Screenshots: `docs/phase_7/screenshots/smoke-01-dashboard.png`, `smoke-02-model.png`,
  `smoke-03-results.png`, `smoke-04-explain.png`, `smoke-05-history.png`, `smoke-06-not-found.png`,
  `smoke-07-business-result.png`, `smoke-08-status.png`, `smoke-09-mobile.png`
- Server logs (JSON, request-correlated): `/tmp/phase7_api.log`
- Startup proof: `model_loaded version=phase3-v1.0.0 in 1.16s`, `startup_complete model_status=ready
  version_match=True`
- Workers: `uvicorn --workers 2` (2 processes observed)
- Auth: `history without key → 401`, `with key → 200`
- CORS: allowed origin receives `access-control-allow-origin`, `https://evil.example` receives none

## 5. Reproduce

```bash
# PostgreSQL
PGBIN=./.venv/lib/python3.12/site-packages/pgserver/pginstall/bin
$PGBIN/pg_ctl -D /tmp/pgdata_phase6 -o "-h 127.0.0.1 -p 5433 -k /tmp/pgdata_phase6" -l /tmp/pg_phase6.log start

# staging-equivalent stack (builds the frontend, starts 2 workers + preview with SPA fallback)
bash qa/start_staging.sh start
bash qa/start_staging.sh status
```

## 6. What a real staging deployment adds

1. A vendor-hosted URL and TLS on a project domain (`domain_https_report.md`).
2. Container orchestration (healthcheck-gated startup, volume persistence) — blocked here.
3. Provider-level monitoring and alerting (`monitoring_report.md` §3).
4. Cross-browser verification (Firefox/WebKit still cannot launch in this sandbox).
