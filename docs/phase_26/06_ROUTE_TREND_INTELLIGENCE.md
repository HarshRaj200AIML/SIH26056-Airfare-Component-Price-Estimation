# 06 — Route trend intelligence

Implementation: `analytics.routes()` in `backend/app/services/temporal_intelligence/analytics.py`.
Evidence: `artifacts/phase_26/routes.json`, `/api/v1/temporal-intelligence/routes`,
`/routes/{source}/{destination}`.

## Coverage

All **30** directional routes are analysed from recorded observations. Each row carries: `n`, mean,
median, min, max, standard deviation, P25/P50/P75/P90, IQR, IQR outlier count and share, the trimmed
summary, cabin counts, airline counts and shares, the route's booking-window median curve, an
evidence status, and the Phase 25 reliability record.

## Range of recorded route medians

| Lowest medians | n | Median |
|----------------|---|--------|
| Delhi–Hyderabad | 9,328 | ₹6,109 |
| Hyderabad–Delhi | 8,506 | ₹6,138 |
| Mumbai–Delhi | 14,809 | ₹6,300 |

| Highest medians | n | Median |
|-----------------|---|--------|
| Kolkata–Chennai | 6,653 | ₹8,589 |
| Bangalore–Chennai | 6,410 | ₹9,241 |
| Chennai–Bangalore | 6,493 | ₹10,469 |

These are recorded medians, not current prices. Every route has thousands of observations, so no
route is flagged `insufficient` on sample size; the reliability category is a separate, model-error
property.

## Phase 25 reliability join

The join is read-only from `artifacts/phase_25/segments/route.json`:

| Route | Phase 25 category | Test MAE | Interval coverage |
|-------|-------------------|----------|-------------------|
| Hyderabad–Bangalore | **LOW** | ₹10,503.19 | 32.76 % |
| Chennai–Bangalore | LOW | ₹5,084.27 | 68.37 % |
| Chennai–Hyderabad | LOW | ₹4,173.05 | 64.95 % |
| Delhi–Kolkata | LOW | ₹4,038.63 | 69.07 % |
| Bangalore–Chennai | MODERATE | ₹2,931.81 | 78.36 % |
| Hyderabad–Chennai | MODERATE | ₹2,247.46 | 73.73 % |
| Delhi–Chennai | MODERATE | ₹2,191.76 | 86.52 % |
| other 23 routes | HIGH | — | — |

The counts match Phase 25 exactly: 4 LOW, 3 MODERATE, 23 HIGH.

### Mandatory weak-segment example

Hyderabad–Bangalore remains the documented weak segment:

- recorded median ₹7,091 from 7,854 observations;
- Phase 25 test MAE ₹10,503.19 with a mean residual of +₹14,906.73 and only 32.76 % interval
  coverage;
- category **LOW**, surfaced as a red badge in the route table and as an explicit warning in the
  route detail panel.

The dashboard ranks routes by model MAE by default, so this segment appears first rather than being
buried.

## Booking-window behaviour per route

Each route carries its own seven-bucket median curve. The detail endpoint returns it, and the UI
shows it when a route is opened. This is the supported way to look at "how do recorded fares for
this route differ across booking windows" without pretending the buckets are a time series.

## Comparison capability

The route list supports search, sort by MAE / sample count / median / route name, ordering and
pagination (1–100 per page). Two routes can be compared by reading their rows side by side: median,
P25–P75, sample sufficiency, airline mix and reliability category travel together, which prevents the
common mistake of comparing medians from incomparable mixes.

## Guardrails

- No route statistic is described as a current or bookable fare.
- No route-level seasonality is claimed (no timestamps).
- No route is presented as reliable when its Phase 25 category says otherwise.
- Sample counts are never hidden; a thin group is labelled, not silently ranked.

Continue with `07_AIRLINE_TREND_ANALYSIS.md`.
