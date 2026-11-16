# Phase 3 — Feature Audit

Audit of every column in `data/features/feature_dataset.parquet` (300,153 × 42) against the model's needs.
Counts below were computed from the file, not carried over from Phase 2 notes.

> **Correction to Phase 2 documentation:** the model allowlist is **27** columns, not 36.
> `data/features/feature_allowlist.csv` was counted directly. The Phase 2 README and
> `docs/feature_engineering.md` have been corrected.

## 1. Target

| Column | Type | Range (observed) | Notes |
|---|---|---|---|
| `price` | float64 | 1,105 – 123,071, median 7,425, mean 20,890 | Fare in INR, single adult, one direction. **Never a model input.** |

## 2. Classification of all 42 columns

### 2.1 Numerical model features (13)

| Feature | Type | Why it is usable | Risk |
|---|---|---|---|
| `days_left` | int | The booking-window signal; 100% coverage, 49 values, 1–49 | None at inference — known when the user searches |
| `duration_minutes` | int | Journey length; correlates with fare (Spearman 0.319) | Proxy for distance; collinear with `duration_per_stop` |
| `total_stops` | int | Ordinal 0/1/2 | Ordinality is defensible here |
| `is_nonstop` | int | Derived from stops | Duplicate information at binary resolution |
| `departure_hour_proxy` | float | Slot midpoint hour | **Proxy**, not an observed clock time |
| `arrival_hour_proxy` | float | Slot midpoint hour | **Proxy**, not an observed clock time |
| `departure_slot_ordinal` | int | Slot ordering 0–5 | Duplicate of the categorical slot; kept for linear models |
| `arrival_slot_ordinal` | int | Slot ordering 0–5 | as above |
| `is_red_eye` | int | Late-night departure flag | Sparse |
| `is_early_departure` | int | Early-morning flag | Sparse |
| `is_low_cost` | int | Curated carrier attribute | Not fare-derived, so no leakage |
| `duration_per_stop` | float | Interaction proxy | Strongly collinear with duration |
| `is_metro_pair` | int | Both endpoints are metros | **Constant = 1** on this corpus (zero variance) |

### 2.2 Categorical model features (7)

| Feature | Cardinality | Why usable | Note |
|---|---|---|---|
| `airline` | 6 | Carrier pricing differences | Strong level effect |
| `class` | 2 | Cabin | Dominant level shifter (Business median 9.21× Economy) |
| `source_city` | 6 | Origin effects | |
| `destination_city` | 6 | Destination effects | |
| `route_id` | 30 | Directional route | Encodes source×destination jointly |
| `departure_slot` | 6 | Time-of-day bin | Label form of the ordinal proxy |
| `arrival_slot` | 6 | Time-of-day bin | as above |

### 2.3 Excluded, with reasons

| Column | Category | Reason for exclusion |
|---|---|---|
| `flight` | identifier | 1,561 values; one-hot would add 1,561 sparse columns and let the model memorise services. It is also the split grouping key — using it as a feature would leak the group structure into the model |
| `route` | redundant | Byte-identical to `route_id` |
| `route_unordered` | redundant | Deterministic function of `route_id` (sorted pair) |
| `duration_hours` | redundant | `duration_minutes / 60` |
| `booking_window_category` | redundant | Binned `days_left`; the raw value carries strictly more information for trees |
| `lead_time_group` | redundant | Coarser binning of the same column |
| `is_same_city` | constant | Always 0 (validated in Phase 2) |
| `is_metro_pair` | constant | Always 1 on this corpus; kept in the spec for portability but harmless |
| `itinerary_group_id` | grouping key | Used for CV/splits only |
| `row_id`, `split` | bookkeeping | |
| `audit_flag_*` (8 cols) | quality labels | Post-hoc quality judgements; using them would let the model learn from the audit, not the market |
| `price_zscore`, `group_median_price`, `group_ratio`, `outlier_class`, `iqr_*` (not in this file but in `outlier_flags.parquet`) | **leakage-prone** | All computed **from the target** — including any is textbook target leakage |

### 2.4 Leakage-prone inventory (explicit)

| Feature/column | Leak type | Status |
|---|---|---|
| Anything in `outlier_flags.parquet` (`price_zscore`, `group_ratio`, `outlier_class`, `iqr_lower/upper`, `group_median_price`) | target-derived | **Excluded**, asserted by `FORBIDDEN_FEATURES` |
| `flight` | group/identifier leakage (split key) | **Excluded** |
| Frequency or target encodings of route/airline | preprocessing leakage if fitted globally | **Not created**; if added, fold-fitted only |
| `booking_date` derived from `days_left` | fabricated observation | **Never created** (no date to derive from) |
| Calendar features | unsupported | **Not created** |

## 3. Feature usefulness summary (to be tested, not asserted)

| Feature group | Expectation | How Phase 3 tests it |
|---|---|---|
| `days_left` | Strong, non-monotone; the project's core signal | Permutation importance + SHAP + ablation of top-k |
| `class` | Largest level effect | Permutation importance; per-cabin error analysis |
| `airline` | Moderate level effect, partly confounded with cabin mix | Permutation importance; per-airline error |
| `route_id` | Moderate; carries distance/ demand | Permutation importance; per-route error |
| `duration_minutes` | Moderate; distance proxy | Permutation + SHAP |
| `total_stops` | Weak-to-moderate | Permutation + SHAP |
| Slot proxies | Weak | Permutation; if ~0, say so |
| `is_metro_pair`, `is_same_city` | Zero (constant) | Zero importance expected; documented, not silently dropped from the spec |

Expectations are hypotheses. The report states what was **measured**, and any feature that turns out to
contribute nothing is reported as such rather than quietly removed.

## 4. Final model input schema

- **Numeric (13):** `days_left`, `duration_minutes`, `total_stops`, `is_nonstop`, `departure_hour_proxy`,
  `arrival_hour_proxy`, `departure_slot_ordinal`, `arrival_slot_ordinal`, `is_red_eye`, `is_early_departure`,
  `is_low_cost`, `duration_per_stop`, `is_metro_pair`
- **Categorical (7):** `airline`, `class`, `source_city`, `destination_city`, `route_id`, `departure_slot`,
  `arrival_slot`
- **Target:** `price`

The inference contract in §14 of the brief maps onto this schema; user-facing inputs (`airline`,
`source_city`, `destination_city`, `duration`, `stops`, `days_left`, `cabin`) are transformed by the same
`src/features/build_features.py` path used in training, so serving cannot drift from training.
