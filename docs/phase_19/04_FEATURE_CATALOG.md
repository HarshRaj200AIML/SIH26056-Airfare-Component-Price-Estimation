# Phase 19 — Feature Catalog

`GET /api/v1/explanations/features` reads the loaded model's schema and returns all 20 source
features, their labels, kind, dtype, input field and description, plus the 75 transformed columns.
The catalog never contains a filesystem path or environment value.

## Source features

| Feature | Label | Kind | Dtype | Request field |
|---|---|---|---|---|
| `days_left` | Days left | input | numeric | `days_left` (supported 1–49) |
| `duration_minutes` | Duration minutes | derived | numeric | `duration` (hours → minutes) |
| `total_stops` | Total stops | derived | numeric | `stops` (zero/one/two_or_more → 0/1/2+) |
| `is_nonstop` | Is nonstop | derived | numeric | — |
| `departure_hour_proxy` | Departure hour proxy | derived | numeric | `departure_slot` |
| `arrival_hour_proxy` | Arrival hour proxy | derived | numeric | `arrival_slot` |
| `departure_slot_ordinal` | Departure slot ordinal | derived | numeric | `departure_slot` |
| `arrival_slot_ordinal` | Arrival slot ordinal | derived | numeric | `arrival_slot` |
| `is_red_eye` | Is red eye | derived | numeric | `departure_slot` |
| `is_early_departure` | Is early departure | derived | numeric | `departure_slot` |
| `is_low_cost` | Is low cost | derived | numeric | `airline` |
| `duration_per_stop` | Duration per stop | derived | numeric | `duration`, `stops` |
| `is_metro_pair` | Is metro pair | derived | numeric | `source_city`, `destination_city` |
| `airline` | Airline | input | categorical | `airline` |
| `class` | Class | input | categorical | `cabin` |
| `source_city` | Source city | input | categorical | `source_city` |
| `destination_city` | Destination city | input | categorical | `destination_city` |
| `route_id` | Route id | derived | categorical | `source_city`, `destination_city` |
| `departure_slot` | Departure slot | input | categorical | `departure_slot` (defaults Morning) |
| `arrival_slot` | Arrival slot | input | categorical | `arrival_slot` (defaults Afternoon) |

Notes:

- `class` is the model's cabin feature; the API request field is `cabin`.
- `is_metro_pair` is constant 1 in this corpus, so its local attribution is normally zero.
- Derived features have no direct user-supplied value (`input_value=null`); the UI labels them
  “derived”.
- The model supports `days_left` 1–49. Values outside that range are rejected as unsupported rather
  than extrapolated.

## Aggregation

The preprocessing step produces **75 transformed columns** (one-hot levels and scaled numerics). SHAP
is computed on those columns, then each one-hot group is summed back into its source feature. The
result is exactly 20 contributions per row. With `top_k=20`, the verification confirms the returned
feature set is identical to this catalog for every scenario.

## Catalog limitations

The response also includes the standard explanation limitations, including:

- attributions describe the model, not an airline's decision;
- no global importance substitution;
- no weekday/month/season/holiday effects (no date in the corpus);
- conformal bounds are empirical model error, not a guaranteed fare range;
- correlated inputs share attribution arbitrarily;
- derived flags are computed by the backend.
