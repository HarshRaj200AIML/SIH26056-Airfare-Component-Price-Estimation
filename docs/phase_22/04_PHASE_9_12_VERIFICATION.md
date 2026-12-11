# Phase 22 — 04 Phase 9–12 Verification

## Phase 9 — Database architecture

| Check | Evidence | Status |
|---|---|---|
| ORM models | `backend/app/database/models.py` (prediction history + intelligence tables) | present |
| Alembic migrations | `0001_create_prediction_history`, `0002_create_intelligence_tables`, `0003_phase12_16_integration` | apply cleanly on SQLite |
| SQLite migration path | exercised by the test fixtures on every backend run | pass |
| PostgreSQL configuration | `DATABASE_URL` configurable; psycopg2 driver installed | configured |
| PostgreSQL execution | `TEST_POSTGRES_URL` not set; 10 tests skipped | **unverified** |
| Constraints | unique/pk/index definitions in migrations; schema tests pass (Phase 9 suite) | pass |

No destructive migration was run. The live API persisted a prediction to the local SQLite database
as part of the canonical test, confirming the write path.

**PostgreSQL is not verified.** It is documented as a remaining environment limitation, not as a
pass.

## Phase 10 — Buy Now vs Wait

Live check: `POST /api/v1/advice` with ₹5,200 on the canonical itinerary returned
`decision: insufficient_evidence`, `reason_code: quote_within_band`, a computed interval comparison
(quoted ₹5,200, delta +₹1,809.42, position `inside`) and a rationale explaining that a quote inside
the model’s error band cannot be separated from model error.

- Decision vocabulary is the documented `buy_now | wait | insufficient_evidence`.
- Output explains itself and never claims a guaranteed saving; `potential_savings` is `null` here.
- Validation: nonsensical quotes are rejected (frontend tests).
- Phase 10 suite: **25 passed**, exit 0.

## Phase 11 — Fare Calendar

Live check: `POST /api/v1/fare-calendar` returned ranked booking windows with the days-before-
departure axis, lowest-window highlight, interval widths and a meaningful-difference flag.

Critical limitation preserved and displayed: `days_left` is the published booking window, **not a
calendar date**. No weekday, month, season, holiday or festival effect is modelled or claimed.

- Phase 11 suite: **21 passed**, exit 0.
- Frontend FareCalendarPage tests: 7 passed, including “never hides a wide interval”.

## Phase 12 — Smart Route & Budget Optimizer

Live check: `POST /api/v1/routes/optimize` (Delhi→Mumbai, ₹6,000 budget) returned
`supported: true`, a feasibility verdict, ranked candidates with intervals and a stated ranking
method. Connecting options are two independent model estimates, not bookable itineraries — the
response and UI label this explicitly.

- Validation: unknown/unsupported city pairs return a structured unsupported answer, not invented
  availability.
- Phase 12 suite: **17 passed**, exit 0.
- Cold-call latency is the highest of the read paths (~3.5 s first call, multiple model evaluations
  per candidate set); warm calls are sub-second. Recorded in report 16.

No live airline inventory or availability was fabricated anywhere in this phase.
