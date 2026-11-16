# Advanced EDA Report

_Generated 2026-11-15T08:47:04Z. Figures: `reports/figures/`. Charts are described with what they
measure, what this run shows, and the limitation that comes with it._

## Data shape

`300,153` booking options across `6` airlines and `30`
directional routes, with `10005.1` observations per route on average.
Economy is `68.85%` of rows.

## A. Overall fare distribution

- **Measures:** the shape of the target.
- **Shows:** median fare ₹7,425; P25 ₹4,783;
  P75 ₹42,521; P99 ₹76,736;
  skew `1.0614`, excess kurtosis `-0.3963`.
- **Limitation:** the distribution mixes two cabins, so it is bimodal in log space; it is not the
  distribution of any single product.
- **ML implication:** right-skewed target + multiplicative structure ⇒ log1p target is the sensible
  default, with raw-unit metrics reported for interpretability.

## B. Cabin

Economy median ₹5,772 vs Business median ₹53,164 —
a `9.21×` level difference. Cabin is a level shifter, so aggregate MAE
across cabins is dominated by the cabin mix; per-cabin metrics are mandatory in Phase 3.

## C. Airline

Median fares range from ₹3,276 (AirAsia) to
₹15,543 (Vistara) — a
`4.74×` spread. Part of this is cabin mix per carrier, not
carrier pricing per se.

## D. Route

Cheapest route `Delhi-Hyderabad` at ₹6,109 median; priciest
`Chennai-Bangalore` at ₹10,469.

## E. Booking window

Median fare is ₹15,163 at `days_left=1`
and ₹5,949 at `days_left=49`;
the cheapest median occurs at `days_left=47` and the most expensive at
`days_left=2`. The relationship is **not monotone**, which is why a
linear term alone will underfit this feature.

## F. Duration and stops

Spearman ρ(duration, fare) = `0.319`. Median non-stop fare
₹4,499 vs one-stop ₹7,959
(`1.77×`). One-stop itineraries in this corpus are often long
connections, so the effect is entangled with duration.

## G. Time of day

Departure/arrival are **6-slot bins**, not clock times. Slot effects are modelled as an ordinal proxy
plus a categorical label; the corpus cannot support minute-level time-of-day analysis.

## H. Weekday / weekend / seasonality — NOT SUPPORTED

The corpus has **no travel-date column**, so weekday, weekend, month and season cannot be analysed
or modelled. This is a hard limitation of the source, recorded in the manifest, not an omission.

## I. Correlations

Spearman matrix in `reports/figures/h_correlation_heatmap.png`. Rank correlation is used because the
target is heavily skewed. Expect `days_left` and `duration_minutes` to be the informative numeric
predictors, with cabin/airline carrying most of the level information.

## Route × booking-window detail

| route               |     n |   days_left_min |   days_left_max |   days_left_distinct |   median_fare_le7d |   median_fare_ge21d |   short_vs_long_ratio |
|:--------------------|------:|----------------:|----------------:|---------------------:|-------------------:|--------------------:|----------------------:|
| Delhi-Mumbai        | 15289 |               1 |              49 |                   49 |            14408.5 |                5857 |                2.46   |
| Mumbai-Delhi        | 14809 |               1 |              49 |                   49 |            14199   |                5915 |                2.4005 |
| Delhi-Bangalore     | 14012 |               1 |              49 |                   49 |            11940   |                4500 |                2.6533 |
| Bangalore-Delhi     | 13756 |               1 |              49 |                   49 |            12319   |                4500 |                2.7376 |
| Bangalore-Mumbai    | 12939 |               1 |              49 |                   49 |            12397   |                6568 |                1.8875 |
| Mumbai-Bangalore    | 12885 |               1 |              49 |                   49 |            13182   |                6450 |                2.0437 |
| Mumbai-Kolkata      | 12602 |               1 |              49 |                   49 |            13293   |                5949 |                2.2345 |
| Delhi-Kolkata       | 11934 |               1 |              49 |                   49 |            14215   |                6454 |                2.2025 |
| Kolkata-Mumbai      | 11467 |               1 |              49 |                   49 |            13878   |                6067 |                2.2875 |
| Delhi-Chennai       | 10780 |               1 |              49 |                   49 |            13822   |                4979 |                2.7761 |
| Kolkata-Delhi       | 10506 |               1 |              49 |                   49 |            14789   |                6354 |                2.3275 |
| Mumbai-Hyderabad    | 10470 |               1 |              49 |                   49 |            11664   |                4689 |                2.4875 |
| Mumbai-Chennai      | 10130 |               1 |              49 |                   49 |            14074   |                4877 |                2.8858 |
| Hyderabad-Mumbai    | 10064 |               1 |              49 |                   49 |            13589   |                4783 |                2.8411 |
| Bangalore-Kolkata   | 10028 |               1 |              49 |                   49 |            15127.5 |                7004 |                2.1598 |
| Kolkata-Bangalore   |  9824 |               1 |              49 |                   49 |            14620   |                7053 |                2.0729 |
| Chennai-Delhi       |  9783 |               1 |              49 |                   49 |            13443   |                5206 |                2.5822 |
| Chennai-Mumbai      |  9338 |               1 |              49 |                   49 |            16488   |                5037 |                3.2734 |
| Delhi-Hyderabad     |  9328 |               1 |              49 |                   49 |            11310   |                5772 |                1.9595 |
| Bangalore-Hyderabad |  8928 |               1 |              49 |                   49 |            13187   |                6262 |                2.1059 |

