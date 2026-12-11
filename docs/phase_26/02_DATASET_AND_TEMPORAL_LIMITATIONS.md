# 02 — Dataset and temporal limitations

## What the corpus contains

300,153 recorded domestic flight observations, 42 prepared columns of which 20 are model features.
Two cabins, six airlines, 30 directional routes, `days_left` between 1 and 49, fares between ₹1,105
and ₹123,071.

## What the corpus does **not** contain

- No departure date.
- No booking date or booking timestamp.
- No observation or scrape period.
- No year, month, week, weekday or holiday field.
- No repeated observation of the same itinerary over successive booking moments.

`days_left` counts days before departure. It says "this flight was booked N days before it left",
not "this fare was observed on 3 March". Any calendar or seasonal derivation from it would be
fabrication.

## Consequences, stated in the product

The API returns, and the dashboard displays:

```
TRUE_TIME_SERIES_FORECASTING_NOT_SUPPORTED_BY_CURRENT_DATA
```

Specifically:

| Claim | Available? | Reason |
|-------|-----------|--------|
| Fare distribution of recorded flights | Yes | Descriptive statistics |
| Fare by booking-window bucket | Yes | `days_left` exists |
| Route / airline / cabin comparison | Yes | Group labels exist |
| Calendar month or weekday effect | No | No dates |
| Holiday seasonality | No | No dates, no holiday calendar mapping |
| Year-over-year change | No | No year |
| Chronological trend or forecast | No | No timestamps; random split is not chronological |
| Future fare guarantee | No | Not supported by any recorded evidence |

The random group-disjoint split controls leakage between related itineraries; it is **not**
chronological validation. Phase 26 therefore withholds every temporal-generalisation claim, including
for its own experiments.

## Data-quality audit

Evidence: `artifacts/phase_26/data_quality.json`.

| Check | Result |
|-------|--------|
| Rows total / accepted / rejected | 300,153 / 300,153 / **0** |
| Rejection reasons | none |
| Duplicate itineraries (airline, route, cabin, duration, days_left, stops, price) | 15,382 |
| Missing price / days_left / duration / airline / route / cabin | 0 |
| Non-positive fares | 0 |
| Fare range | ₹1,105 – ₹123,071 |
| `days_left` range | 1 – 49 |
| Phase 2 audit flags (all seven) | 0 |

The 15,382 duplicate itineraries are **not** removed. They are legitimately identical feature rows
that differ only in identifiers, and deleting them would change every sample count in Phase 1–25
analytics. They are disclosed instead. This is why "no rows deleted" is printed in the dashboard
rather than a hidden filter.

## Handling of extreme fares

The IQR rule counts rows outside `[P25 − 1.5·IQR, P75 + 1.5·IQR]` and publishes both the full and a
1st–99th percentile trimmed summary. Only 123 of 300,153 rows (0.04 %) are IQR outliers on the whole
corpus; without trimming, the mean (₹20,890) sits far above the median (₹7,425) because the corpus
mixes Economy and Business. The trimmed median equals the median, which is the honest statement that
the corpus's spread comes from cabin mix, not from a handful of extreme rows.

## Interpretation rules used throughout

1. Statistics describe *recorded* fares. They are never called live, current or bookable.
2. Cross-sectional differences (window, route, airline) are descriptive, not causal.
3. A comparison label is applied only above the Phase 25 minimum of 30 observations.
4. No statistic is extrapolated to a future date.
5. Experiments are labelled `experimental_not_active` everywhere they appear.

Continue with `03_HISTORICAL_TREND_INTELLIGENCE.md`.
