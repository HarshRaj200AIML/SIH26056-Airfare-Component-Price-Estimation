# Phase 9 — Architecture & Data Foundation

Status: **design complete, data foundation implemented and tested**. No new endpoint is exposed yet;
Phase 10 onwards adds services behind these contracts.

## 1. Audit of what already exists (read from the repository, not assumed)

| Layer | Reality |
|---|---|
| App factory | `backend/app/main.py` — `create_app(settings)`, lifespan loads the model once, stores `app.state.{model_service,database,prediction_service,explanation_service}` |
| Routes | `prediction` (`/api/v1/predict`, `/predict/explain`), `history` (`/api/v1/predictions`, `/{id}`), `airlines`, `routes` (+`/cabins`, `/stops`), `model_info`, `health` (`/health`, `/ready`) |
| Services | `ModelService` (artefact + schema + version check), `PredictionService` (predict/explain/history), `ExplanationService` (SHAP, cached) |
| Persistence | `Database` (one engine, short-lived sessions), `PredictionRepository` (only query site), one table `prediction_history` |
| Migrations | Alembic, revision ids `0001_create_prediction_history`, now `0002_create_intelligence_tables` |
| Config | pydantic-settings; `NoDecode` CORS list; production requires `API_KEY` |
| Middleware | request id + access log, body-size cap (32 KiB), in-process rate limit on `{prefix}/predict`, CORS allowlist |
| Auth | shared `X-API-Key` (constant-time compare) on history only |
| Frontend | React 19 + Vite, routes `/`, `/predict`, `/results`, `/explain`, `/history`, `/model`, `/status`, in-app 404; `PredictionContext` |
| Deploy | `backend/Dockerfile`, `frontend/Dockerfile`, `deploy/docker-compose.prod.yml` + Caddy, GH Actions `ci`/`deploy-*` |

Consequences for the design: reuse `ModelService` as the single model entry point (never load a second
copy of the artefact), reuse `Database.session()` for transactions, reuse `PredictionRepository`'s
style (parameterised ORM only), and put new code in `backend/app/services/` + `backend/app/api/routes/`
rather than inventing a parallel layer.

## 2. Service boundaries

Eight services, one per capability, each with a single reason to change:

| Service | Owns | Reads | Writes | Reuses |
|---|---|---|---|---|
| `FareDecisionService` | BOOK/WAIT/INSUFFICIENT_EVIDENCE logic | `ModelService` prediction + interval | `fare_scenarios`, `fare_recommendations` | `PredictionService.estimate` data path (in-process, no HTTP) |
| `FareCalendarService` | day-offset grid, cheapest window, heatmap cells | `ModelService` | `fare_scenarios` (bulk, `origin_kind='calendar'`) | same predictor, batched |
| `FareAlertService` | alert CRUD, ownership, dedup, evaluation | `ModelService`, alert rows | `fare_alerts`, `fare_alert_events` | `NotificationPort` (Phase 14) |
| `AlternativeRouteService` | route graph + candidates | verified route/airport metadata only | `route_alternatives` | `ModelService` per candidate |
| `BudgetOptimizerService` | constraint filter + deterministic ranking | `AlternativeRouteService` output | `budget_plans` | — |
| `FareAnomalyService` | robust-z baseline, reference groups, sufficiency gate | `ModelService` estimate + reference statistics | `fare_anomaly_events` | — |
| `EcoRecommendationService` | distance → emissions, cabin multipliers, multi-objective rank | airport coordinates, emission factors | `eco_estimates` | `AlternativeRouteService` candidates |
| `FareExplanationService` | presentation-level explanation assembly | existing `ExplanationService` output | — (no new table) | Phase 4 SHAP service |

Rules:
- **One prediction path.** New services call `ModelService.predict`/`PredictionService` in-process.
  No service re-implements feature building, encoding or interval logic.
- **No service talks HTTP to another service.** They compose in Python; the API layer only validates,
  authorises and serialises.
- **Writes are per-capability.** Each service owns its table(s); nothing writes another's.
- **A missing artefact degrades, never crashes:** services raise `ModelUnavailableError` (503) exactly
  as the existing prediction route does.

## 3. API surface (contracts detailed in `data_contracts.md`)

All new routes live under the existing `/api/v1` prefix, in new sub-paths, so current clients are
untouched.

| Method | Path | Auth | Limit/min |
|---|---|---|---|
| POST | `/api/v1/advice` | public | 60 |
| POST | `/api/v1/calendar` | public | 20 |
| GET | `/api/v1/calendar/airlines` | public | 60 |
| POST | `/api/v1/routes/alternatives` | public | 30 |
| POST | `/api/v1/budget/plan` | public | 30 |
| POST | `/api/v1/anomaly/score` | public | 60 |
| POST | `/api/v1/eco/estimate` | public | 60 |
| POST | `/api/v1/alerts` · GET list · GET one · PATCH · DELETE | `X-API-Key` | 30 |
| GET | `/api/v1/alerts/{id}/events` | `X-API-Key` | 60 |
| POST | `/api/v1/internal/alerts/evaluate` | `X-API-Key` + `X-Scheduler-Token` | 6 |

Backward compatibility: no existing path, method, response model or status code changes. New response
fields (e.g. `other_contributions_inr` added in Phase 8) stay optional with defaults.

## 4. Data provenance and feature availability

Every response and row carries the same five provenance facts:

| Fact | Where | Values |
|---|---|---|
| Source | `evidence`, `data_quality`, `factor_source`, `method` | `model_estimate`, `observation`, `verified_metadata`, `derived`, `approximate`, `robust_z`, … |
| Timestamp | `created_at` (db-assigned, tz-aware) + response `generated_at` | ISO-8601 UTC |
| Observed vs estimated | `evidence` / `data_quality` | explicit, never implied |
| Confidence/uncertainty | `confidence` + interval bounds + `data_sufficiency` | `low/medium/high/unknown`; `sufficient/insufficient` |
| Limitations | response `limitations[]` + `methodology` | free text, stable per feature |

Feature availability matrix — the honest core of this phase:

| Input | Available? | Consequence |
|---|---|---|
| airline, route, cabin, stops, duration, `days_left` | ✅ in the corpus | supported model inputs |
| departure date / weekday / month / festival | ❌ **not in the dataset** | calendar is a **day-offset** grid, labelled scenario-based; no weekday effect is claimed or fed |
| booking timestamp | ❌ | no "price trend over time", no forecast |
| live fare feed | ❌ | no observation-based alerting; alerts are model-estimate based and say so |
| aircraft type / operational data | ❌ | emissions labelled `approximate` |
| airport coordinates & route metadata | ✅ (repo config + verified public coordinates to be added in Phase 12) | distance/route features allowed |

## 5. Uncertainty conventions

1. **Never a bare point.** Any fare-bearing response includes `lower_bound`/`upper_bound` from the
   existing split-conformal intervals (nominal 80 %, measured 81.92 %; per cabin).
2. **Two different numbers stay distinct:** the *model* interval (statistical) and a *decision*
   confidence (`low/medium/high`) derived from interval width relative to the estimate and from
   evidence availability. They are never merged into one "confidence %".
3. **No fabricated probabilities.** Buy/wait returns a decision + rationale, not "62 % chance it drops".
4. **Insufficiency is a valid answer:** `insufficient_evidence` when the quote lies inside the interval,
   when no quote was supplied for a comparison claim, or when a reference group is too small.
5. **Anomaly ≠ fraud:** `normal | unusual | highly_unusual` describes deviation from a reference group.

## 6. Authorisation and rate limiting

- Public estimate endpoints stay public (as `/predict` is today), protected by the existing
  in-process limiter with per-route budgets in the table above.
- Alert endpoints require `X-API-Key` (existing dependency) **and** scope every query by
  `owner_key = HMAC-SHA256(server_pepper, presented_key)[:64]`. The key itself is never stored, and a
  missing owner match returns 404 rather than 403 (no existence leak).
- Documented limitation: a shared key means a shared alert namespace. Real per-user identity needs an
  account system, which is out of scope and must not be faked by treating the key as a user id.
- The scheduler endpoint requires a separate `SCHEDULER_TOKEN`; it is not reachable by browsers.

## 7. Scheduled work

The API runs 2 workers, so a naive scheduler would fire twice. Design:

- **One evaluator, advisory-locked.** `POST /internal/alerts/evaluate` runs `SELECT
  pg_try_advisory_xact_lock(key)`; a worker that cannot get the lock returns `{"skipped": true}`.
- **Invoked from outside** (cron/`systemd` timer/Cloud Scheduler hitting the endpoint with the token),
  not from an in-process timer in each worker. `SCHEDULER_ENABLED=false` by default.
- **Idempotent events.** `dedup_key = sha256(alert_id | slot | evidence | rounded_fare)` and a unique
  constraint `(alert_id, dedup_key)` make a double run a no-op.
- **Honest event semantics.** `evidence='model_estimate'` events never claim a price drop; only
  `evidence='observation'` could, and no observation source exists yet.

## 8. Database conventions (implemented in revision `0002`)

Tables: `fare_scenarios`, `fare_recommendations`, `fare_alerts`, `fare_alert_events`,
`route_alternatives`, `budget_plans`, `fare_anomaly_events`, `eco_estimates`.

- Dialect-neutral types only (`Numeric`, `SmallInteger`, `String`, `Boolean`, `DateTime(timezone=True)`).
- Checks declared inline (SQLite honours checks only at table creation — the suite runs the real
  migration on both engines).
- `prediction_history` untouched: the migration is strictly additive, so Phase 4 code keeps running.
- No duplicated fare columns across tables beyond the row's own result: scenarios store inputs,
  results store outputs, and children reference parents by public id (`scenario_id`, `request_id`,
  `alert_id`) instead of copying them.

## 9. Performance guards

- Calendar: `max_cells` (default 31, hard cap 62) and a per-request prediction cap; one batched
  `predict` call per (airline, cabin) rather than per cell where the model allows it.
- Route search: bounded by verified metadata (6 airlines, 30 known city pairs, ≤2 candidate hubs);
  no combinatorial expansion; candidates capped at 12 before ranking.
- Alerts: index `(owner_key, status)`; evaluation batches active alerts due by `last_checked_at`;
  event listing paginated (`limit ≤ 200`, default 20).
- Caching: only deterministic, pure results (the existing explanation cache). No cache of user alerts.

## 10. Testing strategy for the whole upgrade

| Level | What | Where |
|---|---|---|
| Unit | decision rules, ranking determinism, emission arithmetic, robust-z thresholds | `backend/tests/test_phase{10..15}_*.py` |
| Integration | real app + real SQLite DB + real migrations, per feature | same, via `client`/`isolated_client` fixtures |
| Database | migration up/down, constraints, dedup, cascade, ownership | `test_phase9_schema.py` (+ PostgreSQL when available) |
| Regression | 118 pre-existing backend tests, 69 Phase 2/3, 42 frontend | unchanged suites |
| Contract | response schemas against the OpenAPI document | extend existing frontend contract tests |

## 11. Deliberately not done in this phase

No endpoint, service class or frontend route was added. Phase 9 delivers the schema, the contracts and
the decisions; implementing eight services at once is exactly what the brief forbids.
