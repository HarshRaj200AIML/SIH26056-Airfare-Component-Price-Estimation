# Data Leakage & Split Report

_Generated 2026-11-15T08:47:04Z._

## 1. Requested protocol vs achievable protocol

| Item | Value |
|---|---|
| Phase 1 protocol | 70/15/15 chronological on `departure_date` |
| `departure_date` present | False |
| Protocol supported by this corpus | **False** |
| Strategy actually applied | `group_random` |
| Reason | the corpus has no 'departure_date' column; a chronological split cannot be built from it |
| Consequence | chronological evaluation is deferred to Phase 3 with a dated corpus; the booking-window model is evaluated with a group-disjoint deterministic split and its temporal claim is withheld |

## 2. Split summary

| split      |   rows |   row_pct |   distinct_itineraries |   distinct_routes |   distinct_airlines |   days_left_min |   days_left_max |   days_left_distinct |   price_median |   price_mean |   price_std |   business_share_pct |
|:-----------|-------:|----------:|-----------------------:|------------------:|--------------------:|----------------:|----------------:|---------------------:|---------------:|-------------:|------------:|---------------------:|
| train      | 210116 |     70    |                   3477 |                30 |                   6 |               1 |              49 |                   49 |           7446 |      21051.8 |     22743.7 |                31.54 |
| validation |  45004 |     14.99 |                    773 |                30 |                   6 |               1 |              49 |                   49 |           7692 |      21319.2 |     23234.1 |                30.65 |
| test       |  45033 |     15    |                    802 |                30 |                   6 |               1 |              49 |                   49 |           7021 |      19704   |     21889.2 |                29.81 |


## 3. Leakage checks

| check                                   | status   | severity   | detail                                                                                                                                                                                                                                                                                   |
|:----------------------------------------|:---------|:-----------|:-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| group_disjointness                      | PASS     | critical   | {'train_validation': 0, 'train_test': 0, 'validation_test': 0}                                                                                                                                                                                                                           |
| target_and_forbidden_features           | PASS     | critical   | {'forbidden_in_allowlist': [], 'target_in_allowlist': False}                                                                                                                                                                                                                             |
| duplicate_feature_vectors_across_splits | PASS     | medium     | {'duplicate_vectors_spanning_splits': 0, 'note': 'these are distinct rows (different row_id) with identical model inputs; expected in a market where the same service is observed at several booking windows at the same price'}                                                         |
| route_coverage                          | INFO     | info       | {'routes_in_all_three': 30, 'routes_train_only': 0, 'routes_absent_from_train': 0}                                                                                                                                                                                                       |
| temporal_ordering                       | WARN     | high       | {'date_column_present': False, 'statement': 'not applicable: the corpus has no travel-date column, so no temporal ordering exists to enforce; this is recorded as a limitation, not a pass'}                                                                                             |
| preprocessing_fitted_on_full_data       | PASS     | critical   | {'fitted_columns_found': []}                                                                                                                                                                                                                                                             |
| distribution_shift                      | PASS     | medium     | {'train_vs_validation': {'price_ks': {'statistic': 0.0277, 'p_value': 4.375e-25}, 'days_left_ks': {'statistic': 0.0042, 'p_value': 0.5299}, 'median_price_delta_pct': np.float64(3.304), 'class_share_delta_pp': np.float64(-0.893)}, 'train_vs_test': {'price_ks': {'statistic': 0.0436 |


## 4. Distribution shift between splits

```
{
  "train_vs_validation": {
    "price_ks": {
      "statistic": 0.0277,
      "p_value": 4.375e-25
    },
    "days_left_ks": {
      "statistic": 0.0042,
      "p_value": 0.5299
    },
    "median_price_delta_pct": 3.304,
    "class_share_delta_pp": -0.893
  },
  "train_vs_test": {
    "price_ks": {
      "statistic": 0.0436,
      "p_value": 1.368e-61
    },
    "days_left_ks": {
      "statistic": 0.0033,
      "p_value": 0.8232
    },
    "median_price_delta_pct": -5.708,
    "class_share_delta_pp": -1.726
  }
}
```

## 5. Verdict

- Critical checks failed: **0** (none)
- Warnings: temporal_ordering

Itinerary groups are disjoint across splits, so no scheduled service is seen in training and then
scored on itself. The unresolved item is **temporal**: without a travel date there is no chronology
to enforce, so no claim of forward-in-time generalisation can be made from this evaluation.
