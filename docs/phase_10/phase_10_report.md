# Phase 10 — AI Buy Now vs Wait Advisor: report

**Scope:** Phase 10 only (Phases 11–16 not started).
**Base:** `a9c3cb3` (Phase 9, tag `phase-9-foundation`).
**Status: PASS.**

## 1. What was built

An advisor that compares the fare a traveller was quoted with the served model's estimate and its
conformal interval, and returns exactly one of `book`, `wait` or `insufficient_evidence` with the rule
that fired and the numbers behind it. It is deliberately **not** a fare forecast.

| Layer | File | Purpose |
| --- | --- | --- |
| Rules | `backend/app/services/decision_engine.py` | pure `decide(DecisionInput) → DecisionOutcome`; no model, no I/O |
| Service | `backend/app/services/advice_service.py` | one `ModelService.predict` call, rules, then optional persistence |
| Contracts | `backend/app/schemas/advice.py` | `AdviceRequest(PredictionRequest)`, `AdviceResponse` and sub-models |
| Persistence | `backend/app/database/repository.py` | `RecommendationRepository.record` → `fare_scenarios` + `fare_recommendations` |
| API | `backend/app/api/routes/advice.py`, `backend/app/main.py` | `POST /api/v1/advice`, tag metadata, rate-limit prefix, service wiring |
| UI | `frontend/src/pages/AdvicePage.tsx`, `App.tsx`, `Sidebar.tsx`, `lib/api/{types,endpoints}.ts` | "Buy or wait" screen, route, nav entry, typed client + response guard |
| Tests | `backend/tests/test_phase10_advice.py`, `frontend/src/pages/AdvicePage.test.tsx` | 25 backend + 5 frontend tests |
| Docs | `docs/phase_10/{decision_engine_design,model_limitations,api_contract,phase_10_report}.md` | design, limits, contract, this report |

No new port, service, secret or dependency was added. Docker/CI/Caddy were not touched.

## 2. Decision rules (implemented and documented)

First match wins: no quote → `insufficient_evidence/no_quote`; relative band width > 1.50 →
`interval_too_wide`; quote over budget with estimate also over budget → `budget_below_estimate`; quote
over budget → `wait/over_budget`; quote below the risk-adjusted lower bound → `book/quote_below_band`;
quote above the upper bound → `wait/quote_above_band` plus an overpayment range; otherwise
`insufficient_evidence/quote_within_band`. Confidence comes from interval width only; `risk_preference`
scales the tolerance band (×1.15/1.00/0.85) and never the model. Full rationale and worked examples:
`decision_engine_design.md`.

## 3. Truthfulness controls

* No probability of a price drop is produced or implied; rationales say so explicitly, and tests assert
  the word "probability" never appears in rule output.
* `provenance.observed` is always `false`; `evidence` is `model_estimate` unless a quote was compared.
* WAIT is defined as "above the model's expectation", with the sentence "not a forecast that the fare
  will fall" embedded in the rule-6 rationale.
* `insufficient_evidence` is returned whenever the quote sits inside the model's own error band, when
  no quote exists, or when the band is too wide — the engine prefers silence to a coin flip.
* Savings are a range against the band (`[quote − U, quote − E]`), never a promise.
* Every response carries the limitations list, so no client can render an answer without them.

## 4. Verification (executed 2026-11-17)

| Check | Command | Result |
| --- | --- | --- |
| Backend suite | `pytest backend/tests -q` (with `TEST_POSTGRES_URL`) | **155 passed** (130 before Phase 10) |
| Phase 2/3 regression | `pytest tests -q` | **69 passed** |
| Phase 10 tests | `pytest backend/tests/test_phase10_advice.py -q` | **25 passed** |
| Lint | `ruff check backend/app backend/tests` | clean |
| Format | `ruff format` applied to all touched Python | clean |
| Frontend tests | `npx vitest run` | **47 passed / 9 files** (42 before Phase 10) |
| Type check | `npx tsc --noEmit` | clean |
| Production build | `npm run build` | succeeded, `AdvicePage` chunk 12.16 kB (4.22 kB gzip) |

### Coverage of the required cases

quote below / inside / above the interval; missing quote; wide interval; invalid route; invalid
`days_left`; Economy **and** Business; budget conflicts (over-budget quote, budget below both); risk
preference changes the band only; determinism; persistence (scenario + recommendation, `evidence`
mapping); database outage → `persisted: false`; rate limiting; response contract; and a `/predict` +
`/predict/explain` regression proving the existing contracts are unchanged. Two tests exist specifically
because SQLite would hide a real defect: the scenario-before-recommendation flush order (PostgreSQL FK)
and the absence of any credential-looking column in either table.

### Live verification against PostgreSQL 16.2 + model `phase3-v1.0.0`

| Request | Decision | `reason_code` | Persistence |
| --- | --- | --- | --- |
| IndiGo/Economy/Delhi→Mumbai/15 d, quote 1,200, no budget | `book` | `quote_below_band` | `persisted: true`, `recommendation_id: 5` |
| same, quote 4,000 | `insufficient_evidence` | `quote_within_band` | `persisted: true` |
| same, quote 6,500 | `wait` | `quote_above_band`, savings 1,238.27 – 3,109.42 | `persisted: true`, `recommendation_id: 6` |
| same, quote 6,500, budget 5,000 | `wait` | `over_budget` | `persisted: true` |
| same, no quote | `insufficient_evidence` | `no_quote`, confidence `unknown` | `persisted: true`, `evidence=model_estimate` |
| `days_left: 0` | 422 | `VALIDATION_ERROR` | — |
| `/predict` regression | 3,390.58, `phase3-v1.0.0` | — | `persisted: true` |

SQL check after the run:
`wait|low|quoted_fare|6500.00|3109.42|15|Economy|phase3-v1.0.0` joined to its scenario row — the advice
is stored with the quote, the savings and the model version, and zero `advice_persistence_failed`
entries appear in the API log.

## 5. Deviation from the approved plan (and why)

* **Interval-width veto raised from 0.80 to 1.50.** With the real artefact, ordinary 80 % conformal
  bands are ≈ ±55 % of the estimate (relative width ≈ 1.10), so a 0.80 veto made *every* itinerary
  return `interval_too_wide`. The gate now fires only for a band wider than 1.5× the estimate, and wide
  bands are propagated as `low` confidence instead of being hidden. Documented in
  `decision_engine_design.md` §4 and covered by a test with a synthetic 170 % band.
* **Bug found and fixed during live verification:** both rows were flushed together, so PostgreSQL
  rejected the recommendation's foreign key (`IntegrityError`) while SQLite's `foreign_keys=OFF` let the
  tests pass. The scenario is now flushed first, and a unit test asserts that order.
* **Savings persisted as the range's upper edge** (`potential_savings`), because the Phase 9 column is
  a single value; the full range stays in the response.

## 6. Known limitations (unchanged from earlier phases)

The advisor inherits every limitation of the model — no departure date/booking timestamp, no
seasonality, single 2022 collection window, six Indian metros, Business over-prediction and two weak
routes. These are spelled out in `model_limitations.md` and in every response. The advisor is public and
not user-scoped: the shared API key is a deployment secret, not an identity, so advice rows must not be
treated as private. A real forecast would need dated, repeated fare observations and time-based
validation, which this corpus does not contain.

Not verified in this phase: the new screen was exercised through its component tests, `tsc` and a
production build, **not** by a human or automated visual pass in a browser; PostgreSQL was verified via
live HTTP against the real server; container/deployment checks remain unavailable as in Phases 8–9.

## 7. Phase-gate checklist

* [x] `docs/phase_10/decision_engine_design.md`
* [x] `docs/phase_10/model_limitations.md`
* [x] `docs/phase_10/api_contract.md`
* [x] `docs/phase_10/phase_10_report.md`
* [x] Decision engine with quote/interval/budget/validity/evidence rules, no fabricated probabilities
* [x] Persistence through Phase 9 tables, no credentials stored, shared key documented as non-identity
* [x] Advisor screen in the existing React architecture (BOOK / WAIT / INSUFFICIENT_EVIDENCE)
* [x] All required tests plus existing regressions; existing tests not weakened
* [x] Checkpoint commit and tag `phase-10-advisor`
* [x] No Phase 11–16 work started
