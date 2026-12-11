# Phase 12 — Route and budget optimizer

Status: **COMPLETE WITH LIMITATIONS** (3 Aug 2026 build of the Phase 12–16 integration; verified on this machine)

* Backend: `backend/app/services/route_optimizer_service.py`, `backend/app/services/reference_data.py`,
  `backend/app/schemas/route_optimizer.py`, `backend/app/api/routes/route_optimizer.py`.
* Frontend: `frontend/src/pages/RouteOptimizerPage.tsx` at `/route-optimizer`.
* Tests: `backend/tests/test_phase12_route_optimizer.py` (17), plus frontend coverage in
  `frontend/src/pages/Phase12Pages.test.tsx`.

## 1. Question the optimiser answers

> For one directional itinerary and a stated budget, which of the routes this model actually supports
> is the best option by a published rule, and how much would each cost?

It is a **ranking of model estimates**, not a search engine against airline inventory. Every candidate
carries its own interval, its duration source and an explicit note about what it is not.

## 2. Candidate construction

### Direct candidates

For each trained carrier that operates the requested directional pair, one candidate is produced by the
existing Phase 3 `ModelService.predict` (no new model, no retraining). Metadata:

* `kind = "direct"`, `stops = 0`, `duration_source = "corpus_median"` unless the caller supplies
  `duration` (then `"request"`).
* `data_quality = "verified_metadata"` — the pair exists in the trained route catalogue.

### Theoretical connecting candidates

For each trained city `hub` where **both** `source→hub` and `hub→destination` are supported routes, a
connecting candidate is the **sum of two independent model estimates** (one per leg). Metadata:

* `kind = "theoretical_connecting"`, `stops = 1`, `via_city = hub`, `legs = ["A→H", "H→B"]`.
* `duration_hours` is the sum of the two corpus-median leg durations; `duration_excludes_layover =
  true`, because the dataset contains no schedule and therefore no layover information.
* `data_quality = "estimated"`.
* No candidate is produced when a leg is unsupported. Nothing is fabricated to fill a gap.

A pair that the model cannot price at all returns `supported: false`, `unsupported_reason`, and an empty
candidate list — never a fallback fare.

## 3. Ranking rule (deterministic, fully disclosed)

Score = sum of the components below (lower is better). The components of each candidate are returned in
`ranking_components`, so the number is auditable rather than a black box.

| Component | Weight | Meaning |
| --- | --- | --- |
| `fare` | 0 … +40 | 40 × normalised position between the cheapest and dearest candidate in *this* request |
| `uncertainty` | 0 … +25 | 25 × min(relative interval half-width / 100 %, 1) |
| `budget` | 0 or +25 … +50 | +25 once the estimate is over budget, plus up to +25 scaled by the overshoot ratio |
| `airline_preference` | −8 or 0 | bonus only for a carrier the caller named in `airlines` |
| `duration_constraint` | 0 or +100 | +100 when a supplied `max_duration_hours` is exceeded |

`feasibility` is `feasible` only when a candidate is inside the budget; without a budget it is
`insufficient_evidence` (the plan still exists, it just cannot be called affordable). Ties break on fare
and then candidate id, so the order is stable across runs.

## 4. API

### `POST /api/v1/routes/optimize`

```json
{
  "source_city": "Delhi",
  "destination_city": "Mumbai",
  "cabin": "Economy",
  "days_left": 15,
  "budget": 8000,
  "airlines": ["IndiGo"],
  "max_duration_hours": 4
}
```

All fields except the two cities and the cabin are optional; `days_left` defaults to 15. Response:
`feasibility`, `candidates[]` (ranked), `recommended_candidate_id`, `recommendation`, `ranking_method`,
`limitations`, `persisted`, `created_at`.

Verified live answers (this machine, SQLite, corpus-backed model):

* Delhi→Mumbai, Economy, 15 days, no budget: 30 candidates, the model-estimate spread is priced per
  carrier; connecting options appear for hubs that pass the two-leg test.
* The same request with `airlines: ["IndiGo"]` and no budget: 5 candidates, best ₹6,584.65, duration
  taken from the corpus median for the pair.

### `GET /api/v1/routes/alternatives`

Query form of the same candidate builder (`?source_city=Delhi&destination_city=Mumbai&cabin=Economy&days_left=15`).
It **does not persist** anything and returns candidates plus `ranking_method`/`limitations`.

### Persistence

A successful optimize call writes one `route_alternatives` row per candidate and one `budget_plans` row
when — and only when — a budget was supplied (`ck_budget_plans_budget_positive` forbids a zero budget).
Candidates map `theoretical_connecting` → the stored `kind = "connecting"`. An unpersisted result still
returns the full answer with `persisted: false` and a `persistence_note`.

## 5. Frontend

`/route-optimizer` submits the form, shows a recommendation card, a ranked grid where each card renders
fare, interval, budget headroom, uncertainty, duration (with `excl. layover` where applicable), the
ranking components (collapsed) and the connecting warnings. Unsupported pairs show a warning alert
instead of an empty list.

## 6. Security and abuse

* Public, like `/predict`; rate limited at the shared 60 req/60 s per client by the existing middleware
  (`/routes/optimize` is in the limited prefix list).
* All inputs are validated against the trained catalogue; unsupported requests return `422`
  `UNSUPPORTED_REQUEST`, not a 500.
* No credentials, no external network calls, no user data beyond the request itself.

## 7. Limitations (disclosed in the API response and in the UI)

1. Fares are **model estimates** from a 2022 training corpus — not live or bookable prices.
2. Connecting itineraries are **two independent leg estimates**, not a through-ticket fare. The
   dataset has no carrier agreement, schedule or layover for them.
3. `duration_excludes_layover: true` marks the true connection time as unknown.
4. The corpus has no departure date, so the ranking cannot react to seasonality or day of week.
5. The scale of the fare term is relative to the candidate set of one request; comparing raw scores
   across requests is meaningless.
6. The corpus contains a known weakness for Hyderabad–Bangalore Business (documented in Phase 3); any
   candidate on that pair inherits it.
7. The optimizer adds latency: 30-candidate requests measured 1.67 s p50 / 5.14 s p95 on this machine
   (see `PERFORMANCE_REPORT_PHASE_12_16.md`).

## 8. Not implemented, on purpose

* `GET /routes/catalog`: `GET /api/v1/routes` already publishes the trained catalogue; a second copy
  would be redundant. The frontend derives its city list from the existing endpoint.
