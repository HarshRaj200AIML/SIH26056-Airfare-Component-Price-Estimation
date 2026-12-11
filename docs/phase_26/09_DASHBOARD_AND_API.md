# 09 — Dashboard and API

## API namespace

`/api/v1/temporal-intelligence` — ten **read-only** endpoints. No POST/PATCH/DELETE route exists
(POST returns 405, asserted by a test).

| # | Method | Path | Purpose | Filters |
|---|--------|------|---------|---------|
| 1 | GET | `/overview` | Coverage, active-model identity, capability code | — |
| 2 | GET | `/fare-distribution` | Overall distribution + cabin/airline/route/stops/duration | `cabin` |
| 3 | GET | `/booking-windows` | Per-bucket statistics and breakdowns | `cabin` **xor** `airline` |
| 4 | GET | `/routes` | Directional route table | `search`, `sort`, `order`, `limit`, `offset` |
| 5 | GET | `/routes/{source}/{destination}` | One route, incl. window curve and reliability | path only |
| 6 | GET | `/airlines` | Airline table with cabin breakdown | `cabin`, `sort`, `order` |
| 7 | GET | `/cabins` | Cabin-level distribution | — |
| 8 | GET | `/forecast-research` | Research protocol, experiments, calibration, decision | — |
| 9 | GET | `/data-limitations` | Documented limitations incl. missing timestamps | — |
| 10 | GET | `/experiments` | Bounded experiment list | `limit`, `offset` |

Design properties:

- Pydantic response models for every endpoint (`backend/app/schemas/temporal_intelligence.py`).
- Bounded pagination (`limit ≤ 100` routes, `≤ 50` experiments) and bounded sort vocabularies; an
  unknown sort returns 422.
- `cabin` + `airline` together return 422 rather than a silently invented cross-tab.
- Unknown cabin, airline or route returns 404. A missing artifact returns 503 with the exact rebuild
  command, never a fabricated number.
- Path parameters are constrained to city-name characters (`^[A-Za-z][A-Za-z ]*$`), so no file path,
  wildcard or model reference can be supplied.
- Aggregates are read from precomputed JSON with an in-process cache; a request never scans the
  300,153-row corpus and never loads a model.

## Dashboard

Route: `/temporal-intelligence` (lazy-loaded), sidebar entry "Temporal intelligence" (NAV 19 items).

| Section | Content |
|---------|---------|
| A. Overview | 300,153 observations, 30 routes, 6 airlines × 2 cabins, booking window 1–49 days, capability badge, evidence version, active model + hash verification |
| B. Fare distribution | Median/P25–P75/mean/σ/IQR-outlier cards; median by cabin (bar); median by airline (bar); stops and duration tables with outlier counts |
| C. Booking windows | Composed chart (median line, P25/P75 dashed, observation bars on a second axis); full bucket table; interpretation text; cabin and airline filters |
| D. Route intelligence | Searchable, sortable table with median, P25–P75, model MAE and Phase 25 badge; row detail shows the route's window medians and the LOW-reliability warning |
| E. Airline intelligence | Table with observations, median, P25–P75, routes served, cabin mix and comparison label |
| F. Forecast research | Capability statement, experiment table with validation/test MAE and Δ vs active, calibration cards with measured coverage, "not active" badge |
| G. Data limitations | The timestamp notice plus the full limitation list |
| H. States | Loading skeletons, error states with retry, empty state for a route search, internal scrolling for long tables |

All values come from the API. There is no placeholder metric, no fabricated percentage and no
client-side confidence estimate.

## Responsive verification (live, 2 Dec 2026)

| Check | Result |
|-------|--------|
| Desktop 1440 × 900 | Renders; `document.scrollWidth = 1425 ≤ 1440`; widest card right edge 1400.8 px |
| Mobile 390 × 844 | Renders; `scrollWidth = 375 ≤ 390` (no horizontal page scroll) |
| Long code token | The capability code wraps (`overflow-wrap:anywhere`) instead of widening the page |
| Tables | Route/airline/experiment/bucket tables scroll inside their cards |
| Console | No errors; all seven section requests returned 200 |
| Screenshots | `artifacts/phase_26/dashboard-desktop-2.png`, `dashboard-mobile.png` |

The header filters were moved from the card header into the card body during verification because
two side-by-side selects overflowed a 390 px viewport.

## API smoke evidence

```
GET /api/v1/temporal-intelligence/overview                → 200
GET /api/v1/temporal-intelligence/fare-distribution       → 200
GET /api/v1/temporal-intelligence/booking-windows         → 200
GET /api/v1/temporal-intelligence/routes?sort=mae&limit=2 → 200 (Hyderabad-Bangalore first, LOW)
GET /api/v1/temporal-intelligence/airlines?sort=n         → 200
GET /api/v1/temporal-intelligence/forecast-research       → 200
```

Continue with `10_EXISTING_FEATURE_INTEGRATION.md`.
