# Phase 25.1 — API and Frontend Verification

Server: `127.0.0.1:8011` (project uvicorn, restarted after the 25.1 changes). Frontend:
`127.0.0.1:5175`. Captured responses are in `artifacts/phase_25_1/api_predict_*.json`.

## The 8 endpoints

| Endpoint | Status | Spot-check |
| --- | --- | --- |
| `/api/v1/reliability/overview` | 200 | coverage 81.92 %, 30 routes, 4 weak, calibration validated |
| `/api/v1/reliability/routes` | 200 | 30 rows, categories and buckets present |
| `/api/v1/reliability/routes/Hyderabad/Bangalore` | 200 | n = 1,450, MAE ₹10,503.19, weak warning |
| `/api/v1/reliability/airlines` | 200 | 6 carriers |
| `/api/v1/reliability/cabins` | 200 | Economy/Business with widths and coverage |
| `/api/v1/reliability/calibration` | 200 | 80/90/95 % per cabin, Phase 3 comparison |
| `/api/v1/reliability/ood-status` | 200 | 176 pairs, 4 rare, bands, vocabularies |
| `/api/v1/reliability/segments` | 200 | all 8 dimensions, bounded pagination |

Unknown route → 404, invalid dimension → 422 (covered by tests; unchanged in 25.1).

## Prediction integration

| Itinerary | Fare | Served interval | Reliability interval | Category | Route context |
| --- | --- | --- | --- | --- | --- |
| Delhi→Mumbai, IndiGo, Economy, 2.17 h, 15 d | ₹3,390.58 | ₹1,519.43 – ₹5,261.73 | **identical** (source `served-phase3-conformal`, ±₹1,871.15) | HIGH | weak: false |
| Hyderabad→Bangalore, IndiGo, Business, 1.5 h | ₹12,270.76 | ₹2,299.11 – ₹22,242.41 | **identical** (±₹9,971.65) | LOW | weak: true |
| Hyderabad→Bangalore, IndiGo, Economy, 1.5 h | ₹4,575.57 | ₹2,704.42 – ₹6,446.72 | **identical** (±₹1,871.15) | HIGH (slice) | weak: true |

The third row is the case the audit was looking for: a genuinely low-error Economy slice on a weak
route. It stays HIGH for the slice and now carries the route-level warning.

## Dashboard (browser)

`/route-reliability` at 1440×900: loads, overview 30 / 0 / 4 / validated, calibration table
₹1,871 / ₹9,970 with 83.42 % / 78.39 %, H–B Business card n = 979, MAE ₹15,057.34, bias
+₹14,906.73, 98.0 % over-predicted, coverage 7.76 %. No console errors, no page overflow.

Mobile 390×844: no horizontal overflow; tables scroll inside their containers.

## Prediction panel (browser)

Hyderabad→Bangalore, IndiGo, Business:

- card: ₹12,270.76, interval ₹2,299.11 – ₹22,242.41;
- panel: `LOW`, interval ₹2,299 – ₹22,242 (same bounds), ±₹9,972, measured coverage 78.39 %,
  evidence `route cabin: Hyderabad-Bangalore|Business`, n = 979, MAE ₹15,057, bias ₹14,907,
  `weak`;
- new line: "Route-level evidence is weak: Hyderabad-Bangalore has a historical MAE of ₹10,503 over
  1,450 test rows. This itinerary's more specific slice is shown above; the route warning still
  applies.";
- no percentage confidence, no statement that the fare is a ticket price.

Mobile 390×844: panel renders with the same content, no page overflow.

Screenshot: `artifacts/phase_25_1/hb_business_panel_1440.png`.

## API ↔ UI agreement

| Evidence | API | UI |
| --- | --- | --- |
| Benchmark fare | ₹3,390.58 | ₹3,390.58 |
| Benchmark interval | 1,519.43 – 5,261.73 | same (card and panel) |
| HB Business category | `LOW` | badge `LOW` |
| HB Business segment | n = 979, MAE 15,057.3366 | n = 979, MAE ₹15,057 |
| HB coverage | 7.76 % | 7.76 % |
| Weak-route flag | `route_context.weak: true` | warning sentence |

Rounding is the only difference (₹15,057.3366 shown as ₹15,057 by `formatINR`), applied by the same
formatter everywhere.
