# Phase 20 — Feature Engineering Audit

## Feature contract

`src/models/feature_spec.py` is the single definition used by training, inference and the API. Phase 20
does not add, remove or reorder features.

### Numeric (13)

`days_left`, `duration_minutes`, `total_stops`, `is_nonstop`, `departure_hour_proxy`,
`arrival_hour_proxy`, `departure_slot_ordinal`, `arrival_slot_ordinal`, `is_red_eye`,
`is_early_departure`, `is_low_cost`, `duration_per_stop`, `is_metro_pair`.

### Categorical (7)

`airline`, `class`, `source_city`, `destination_city`, `route_id`, `departure_slot`, `arrival_slot`.

## Provenance

| Feature | Kind | Source |
|---|---|---|
| `days_left` | input | request `days_left`, published booking window |
| `duration_minutes` | derived | `duration` hours × 60, rounded |
| `total_stops` | derived | `stops` category mapped to 0/1/2+ |
| `is_nonstop` | derived | `total_stops == 0` |
| `departure_hour_proxy` | derived | midpoint of the published six-slot bin (not an observed clock time) |
| `arrival_hour_proxy` | derived | midpoint of the arrival slot bin |
| `departure_slot_ordinal` | derived | slot order 0–5 |
| `arrival_slot_ordinal` | derived | slot order 0–5 |
| `is_red_eye` | derived | departure slot is Late_Night |
| `is_early_departure` | derived | departure slot is Early_Morning |
| `is_low_cost` | derived | carrier membership in a curated low-cost set |
| `duration_per_stop` | derived | minutes / (stops + 1) |
| `is_metro_pair` | derived | both endpoints in the six metros (constant 1 here) |
| `airline`, `class`, `source_city`, `destination_city` | input | request |
| `route_id` | derived | directed source–destination pair |
| `departure_slot`, `arrival_slot` | input | optional request fields, defaults Morning/Afternoon |

## Excluded columns and why

- `flight` — 1,561-value identifier; would memorise services.
- `route`, `route_unordered` — deterministic duplicates of `route_id`.
- `duration_hours` — redundant with `duration_minutes`.
- `booking_window_category`, `lead_time_group` — coarser binning of `days_left`.
- `is_same_city` — constant 0.
- `itinerary_group_id`, `row_id`, `split` — bookkeeping.
- Price-derived columns and quality flags — target leakage / audit-only.

## Transformations

The pipeline applies:

- median imputation to numeric features (no missing values exist, but the inference contract must not
  crash on a partially specified request);
- most-frequent imputation + one-hot encoding (`handle_unknown="ignore"`) to categorical features;
- no numeric scaling (trees are scale-invariant).

The 13 numeric + 7 categorical inputs expand to **75 transformed columns**. The one-hot vocabulary is
learned from the training partition only. Unknown inference categories encode as all-zeros rather than
raising.

## Distribution support

Recorded from the training partition in `models/phase3/feature_schema.json`:

| Feature | Min | Median | Max |
|---|---:|---:|---:|
| `days_left` | 1 | 26 | 49 |
| `duration_minutes` | 50 | 675 | 2,865 |
| `total_stops` | 0 | 1 | 2 |
| `departure_hour_proxy` | 2 | 14 | 22 |
| `arrival_hour_proxy` | 2 | 19 | 22 |
| `duration_per_stop` | 50 | 330 | 1,432.5 |
| `is_metro_pair` | 1 | 1 | 1 |

Target support in training: ₹1,105 – ₹115,211 (the full corpus max ₹123,071 falls in validation/test).

## Quality observations

- `is_metro_pair` is constant; its local SHAP contribution is normally zero.
- Slot proxies are explicitly proxies, not observed clock times.
- No temporal features exist because there is no date column. No weekday/month/season feature was
  invented.
- Times-of-day bins are coarse; exact departure times are not available.
- `days_left` is not a booking timestamp and its capture date is not observable.

## Phase 20 compatibility

Every candidate pipeline uses the same feature order and the same `ColumnTransformer`. The SHAP check
confirms the 75 transformed columns aggregate back to the same 20 source features. HistGradientBoosting
receives the same values in a dense matrix because it rejects sparse input; this is a representation
change only.

## Feature fingerprint

The dataset fingerprint covers all 20 model features plus the target:
`e0b9bf138950f6b22e5faf446f2327ff883378e6098225af6ffe5c64bcacd35b`.
