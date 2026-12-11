# Phase 11 — documentation index

Phase 11 (Smart Fare Calendar) shipped before Phases 12–16 and had no documentation folder in this
worktree. These files were added retrospectively on 2026-11-24 to close that evidence gap. They
document the existing implementation; no behaviour, schema, test or contract was changed.

| File | Contents |
| --- | --- |
| `PHASE_11_FARE_CALENDAR.md` | Feature, method, API contract, frontend behaviour, tests, limitations |

Source of truth for the code:

* `backend/app/schemas/fare_calendar.py`
* `backend/app/services/fare_calendar_service.py`
* `backend/app/api/routes/fare_calendar.py`
* `backend/tests/test_phase11_fare_calendar.py`
* `frontend/src/pages/FareCalendarPage.tsx`

Related earlier documentation: `docs/phase_10/model_limitations.md` (confidence tiers and interval
interpretation are shared with the advisor).
