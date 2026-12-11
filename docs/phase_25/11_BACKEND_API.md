# Phase 25 — Backend API

Router: `backend/app/api/routes/reliability.py`, prefix `/api/v1/reliability`, tag
`reliability`, rate-limited under the same prefix as the other read-only intelligence routes.
Schemas: `backend/app/schemas/reliability.py`. All endpoints are **GET** and read-only.

## Endpoints

| Method & path | Returns |
| --- | --- |
| `GET /api/v1/reliability/overview` | active model identity + hash, corpus evaluation, route/segment counts, calibration status and per-cabin widths, OOD summary, evidence version |
| `GET /api/v1/reliability/routes` | paginated directional-route rows (n, MAE, RMSE, bias, coverage, category), `total`, weak-route list |
| `GET /api/v1/reliability/routes/{source}/{destination}` | one route's metrics, per-cabin and per-airline breakdown, weakness warnings, explanation |
| `GET /api/v1/reliability/airlines` | per-airline metrics with categories |
| `GET /api/v1/reliability/cabins` | per-cabin metrics, half-widths and measured coverage |
| `GET /api/v1/reliability/calibration` | the conformal study: method, splits, levels, per-cabin and overall widths, coverage, Phase 3 reference |
| `GET /api/v1/reliability/ood-status` | training-distribution profile summary: vocabularies, route/pair counts, rare pairs, numeric bands |
| `GET /api/v1/reliability/segments` | segment metrics for any of the 8 dimensions via `?dimension=…&limit=…` |

Query parameters are bounded: `limit` is capped (default 50, max 500), `dimension` is validated
against the fixed list (`422` for anything else), city names are matched case-insensitively
against the recorded vocabulary (`404` for an unknown route).

## Prediction integration

`POST /api/v1/predict` response gains one optional field:

```json
"reliability": {
  "category": "HIGH",
  "evidence_status": "moderate",
  "segment": {"dimension": "route_airline_cabin", "key": "Delhi-Mumbai|IndiGo|Economy", "n": 360, "mae": 739.8881, "bias": 164.03},
  "fallback": {"outcome": "PREDICTION_AVAILABLE", "serves_prediction": true, "reason": "…"},
  "ood": {"flag_count": 0, "highest_severity": "none", "by_kind": {"invalid":0,"unseen":0,"rare":0,"unusual":0}, "is_ood": false},
  "interval": {"level": 0.80, "lower": 1519.43, "upper": 5261.73, "half_width_inr": 1871.15, "method": "split conformal, absolute residuals, Mondrian by cabin", "calibration_status": "validated", "measured_coverage_pct": 83.42, "source": "served-phase3-conformal", "note": "…"},
  "explanation": "HIGH reliability: 360 historical observations, segment MAE 739.8881 INR, no material bias and no out-of-distribution flag.",
  "calibration_available": true,
  "confidence_is_probability": false,
  "evidence_version": "phase25-v1.0.0"
}
```

Rules: additive only, `null` when evidence is unavailable, never blocks or alters the estimate.

## Error behaviour

| Situation | Response |
| --- | --- |
| Evidence artifacts missing | `503` + `ReliabilityDataUnavailableError` envelope |
| Unknown route / unknown group | `404` |
| Unknown dimension or bad pagination | `422` (Pydantic validation) |
| Prediction with unsupported schema | existing `422` path, unchanged |
| Prediction with unknown-but-served inputs | `200` + reliability warning |

## Safety

- No arbitrary file paths, no arbitrary model loading, no writes.
- No local absolute paths in responses (only repository-relative artifact identifiers).
- Evidence is loaded once at start-up and held read-only; failure to load does not crash the app,
  it surfaces as `503` on the reliability endpoints only.
- Request/response shape is covered by Pydantic models, so undocumented fields cannot leak.

## Verified live

Against the running server on `127.0.0.1:8011`:

| Check | Result |
| --- | --- |
| All 8 endpoints | `200` |
| `routes/Hyderabad/Bangalore` | `200` with n = 1,450, MAE 10,503.19 |
| Unknown route | `404` |
| Invalid dimension | `422` |
| `predict` benchmark | `200`, fare ₹3,390.58, category HIGH, interval ₹1,519.43–₹5,261.73 (the served Phase 3 width) |
| Overview evaluation block | coverage 81.92 %, mean width ₹8,571.59 |
