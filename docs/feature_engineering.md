# Feature Engineering Report

_Phase 2. The exported dataset is `data/features/feature_dataset.parquet`; the model allowlist is
`data/features/feature_allowlist.csv` (mirrored in code as `FEATURE_ALLOWLIST`)._

## 1. Principle

Features are built by **one module** (`src/features/build_features.py`) that Phase 3 will import for
both training and serving. Two implementations of feature engineering is the most common way this
class of system fails silently, so the module is the single source of truth.

## 2. Features created (27 in the model allowlist)

### Raw inputs carried through (7)
`airline`, `flight`, `source_city`, `destination_city`, `class`, `departure_time`, `arrival_time`

High cardinality is concentrated in `flight` (1,561) and `airline_route` — both must be encoded
inside CV folds in Phase 3, never on the full dataset.

### Route (5)
| Feature | Definition | Note |
|---|---|---|
| `route` / `route_id` | `source_city + "-" + destination_city` | 30 directional routes |
| `route_unordered` | alphabetically sorted city pair | lets a model share signal across directions |
| `is_metro_pair` | both endpoints in the six metros | constant `1` on this corpus → near-zero variance, kept for serving other corpora |
| `is_same_city` | origin == destination | validated to be always 0 |

### Flight (11)
| Feature | Definition |
|---|---|
| `duration_hours` | as published |
| `duration_minutes` | `round(hours × 60)` |
| `total_stops` | ordinal 0/1/2 (`two_or_more` → 2) |
| `is_nonstop` | `total_stops == 0` |
| `departure_slot`, `arrival_slot` | categorical labels (6 each) |
| `departure_slot_ordinal`, `arrival_slot_ordinal` | 0…5 ordering of the slots |
| `departure_hour_proxy`, `arrival_hour_proxy` | slot midpoint hour (4, 9, 14, 19, 22, 2) |
| `is_red_eye`, `is_early_departure` | Late_Night / Early_Morning flags |
| `duration_per_stop` | `duration_minutes / (total_stops + 1)` |

`*_hour_proxy` is a **proxy**, not an observed clock time — the corpus publishes bins only. That
distinction is recorded here so nobody later mistakes it for real time-of-day data.

### Booking window (3)
| Feature | Definition |
|---|---|
| `days_left` | as published (1–49), integer, non-negative |
| `booking_window_category` | bins `0-3`, `4-7`, `8-14`, `15-30`, `31-60`, `60+` |
| `lead_time_group` | `short` (≤7), `medium` (8–21), `long` (>21) |

Bucketed forms duplicate information at coarser resolution on purpose: trees can split on the raw
value, linear models often do better with the bucket, and the UX can label a bucket.

### Airline (2)
`is_low_cost` (curated carrier attribute, not fare-derived), `airline_route` (interaction key).

## 3. Features deliberately NOT created

| Not created | Why |
|---|---|
| `departure_day / month / weekday / quarter / is_weekend` | **No travel-date column exists.** The code path exists (`temporal_features.build`) and activates automatically when a dated corpus is used; on this corpus it returns `available: False` with a reason instead of fabricating dates |
| `booking_date` / `booking_timestamp` | No capture timestamp; deriving `departure_date − days_left` is impossible without a departure date, and would be marked DERIVED if it were |
| `route_frequency`, `airline_frequency` | Computed across rows ⇒ must be fitted on training folds in Phase 3, so they cannot live in a static dataset without leaking |
| Target / impact encodings | Same reason: fold-fitted, smoothed, out-of-fold |
| Any price-derived aggregate | Explicitly forbidden (see §5) |
| Airport-level features, distance, holiday flags | Need reference data / a date column not present here |

## 4. Encodings planned for Phase 3 (not applied here)

1. One-hot: `airline`, `class`, `departure_slot`, `arrival_slot`, `booking_window_category`,
   `lead_time_group`, `is_low_cost`, `is_nonstop`.
2. Target/impact encoding with smoothing, **fitted per fold**, for `route_id`, `airline_route`,
   `flight`.
3. Numeric: `days_left`, `duration_minutes`, `total_stops`, `*_hour_proxy` — scaled for linear
   models only; trees are scale-invariant.
4. Cyclical encoding only if a dated corpus is introduced (`month_sin/cos`, `weekday_sin/cos`).

## 5. Leakage guards in the module

- `FEATURE_ALLOWLIST` is an **allowlist**, not a denylist: a column must be named to become a
  feature.
- `FORBIDDEN_FEATURES` enumerates the target, price-derived diagnostics (`price_zscore`,
  `group_median_price`, `group_ratio`), outlier labels and date/timestamp columns.
- `assert_no_target_leakage()` runs every pipeline execution and fails the build if the allowlist
  ever intersects the forbidden set.
- Quality flags are exported with an `audit_` prefix and are **outside** the allowlist, so a model
  cannot accidentally learn from a post-hoc quality judgement.

## 6. Verification

`tests/test_features.py` covers: duration conversion, slot ordinals and proxies, route keys,
booking-window bucketing, itinerary-group stability across booking windows, the temporal-features
opt-out, and target-leakage assertions. All pass (see `phase2_completion.md`).
