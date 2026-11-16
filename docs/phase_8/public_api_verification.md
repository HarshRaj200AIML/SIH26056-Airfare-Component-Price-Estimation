# Stage 7 — Public API Verification (contract level)

**Result: NOT RUN against a public deployment (none exists). PASS at contract level against the
production-mode runtime.**

Every request below was executed on 2026-11-16 against the production configuration
(`ENVIRONMENT=production`, 2 uvicorn workers, PostgreSQL, `API_KEY` enforced) serving the **production
frontend build**. This proves the API contract and the model wiring; it does **not** prove a hosted
deployment.

## 1. Endpoint inventory (from the application's own routing)

| Method | Path | Auth | Verified |
|---|---|---|---|
| GET | `/health` | none | ✅ 200, 9.3 ms |
| GET | `/ready` | none | ✅ 200, 4.8 ms |
| GET | `/api/v1/model-info` | none | ✅ 200, 22.9 ms |
| POST | `/api/v1/predict` | none | ✅ 200 |
| POST | `/api/v1/predict/explain` | none | ✅ 200 |
| GET | `/api/v1/predictions` | `X-API-Key` | ✅ 401 without, 200 with |
| GET | `/openapi.json` | none | ✅ (served through the same proxy) |
| GET | `/api/v1/<unknown>` | — | ✅ 404 |

## 2. Results

**Economy prediction** — `{"airline":"IndiGo","source_city":"Delhi","destination_city":"Mumbai","duration":2.17,"stops":"zero","days_left":15,"cabin":"Economy"}`

```json
{"success": true,
 "prediction": {"estimated_fare": 3390.58, "currency": "INR",
                "lower_bound": 1519.43, "upper_bound": 5261.73,
                "interval_nominal_coverage": 0.8,
                "interval_empirical_coverage_pct": 81.92,
                "interval_method": "split conformal (Mondrian by cabin)"},
 "model": {"name": "Random Forest", "version": "phase3-v1.0.0", "family": "bagging"},
 "resolved_inputs": {"stops": 0, "departure_slot": "Morning", "arrival_slot": "Afternoon", …}}
```

**Business prediction** — Vistara, Mumbai→Delhi, 2.1 h, 7 days: **₹32,143.45**.

**Explanation** — `POST /api/v1/predict/explain` returns `baseline_fare 21047.5`,
`positive_total_inr 27250.6`, `negative_total_inr -16154.66`, **8 contributions** (default `top_k = 8`;
`contributions_omitted = 12`, `other_contributions_inr = -978.56`) with the first being
`class: +₹21,041.04 (48.48 % impact share)`. Additivity holds:
`21,047.50 + 12,074.51 − 978.56 = 32,143.45` — exact against the point estimate. (Before the fix in
this phase the visible list alone reached only ₹33,122.01; see `sih_submission_validation.md` §2.)
`methodology` states SHAP TreeExplainer on this exact encoded row; `caveat` states the contributions
are not causal effects.

**Model identity** — `/api/v1/model-info` returns `Random Forest / phase3-v1.0.0`, dataset
`300,153 rows × 20 features, 6 airlines, 30 routes, days_left 1–49`, and the selection rule
("lowest validation MAE … test reported but not used to choose"). This is the trained artefact, not a
stub: the same `best_model.joblib` hash is what `backend/Dockerfile` copies into the image.

**History** — `GET /api/v1/predictions` → **401** without `X-API-Key`, **200** with it; 2 rows listed,
newest first; the predictions above were `persisted: true`.

**Negative cases** — `days_left: 0` → **422** with a field-level error; unknown route → **404**;
body over 32 KiB → **413** (Phase 7); 121st request in a minute from one IP → **429 + Retry-After**
(Phase 7).

## 3. What is still unverified

- The same battery over HTTPS on a public hostname (no deployment).
- TLS to a managed PostgreSQL (`sslmode=require`) — the local database is a plain socket.
- Restart persistence in a container (no container runtime).

## 4. Reproduce

```bash
BODY='{"airline":"IndiGo","source_city":"Delhi","destination_city":"Mumbai","duration":2.17,
       "stops":"zero","days_left":15,"cabin":"Economy"}'
curl -s http://127.0.0.1:8100/ready
curl -s -X POST http://127.0.0.1:8100/api/v1/predict -H 'Content-Type: application/json' -d "$BODY"
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8100/api/v1/predictions          # 401
curl -s -H "X-API-Key: $API_KEY" http://127.0.0.1:8100/api/v1/predictions | head -c 200     # 200
```

(Start the runtime with `bash qa/start_staging.sh start`; the key is the script's test value.)
