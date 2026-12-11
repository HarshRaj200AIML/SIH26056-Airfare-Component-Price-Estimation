# 11 — Data quality and performance

## Data quality before aggregation

`analytics.data_quality()` audits the corpus and is published as `artifacts/phase_26/data_quality.json`.

| Check | Result |
|-------|--------|
| Rows total / accepted / rejected | 300,153 / 300,153 / 0 |
| Missing values in price, days_left, duration, airline, route, cabin, stops | 0 |
| Non-positive fares | 0 |
| Fare range | ₹1,105 – ₹123,071 |
| `days_left` range | 1 – 49 |
| Duplicate itineraries on the eight descriptive keys | 15,382 (disclosed, not deleted) |
| Phase 2 audit flags (7) | all 0 |
| Dataset fingerprint | `c27377aa…aaf7a3`, 24,683,279 bytes |

No source observation is removed. Where a filter could have been applied, the accepted/rejected
counts and reasons are returned instead, so "0 rejected" is an explicit statement rather than an
absence of information.

Aggregation-time rules:

- quantiles computed directly from recorded values, no imputation;
- an empty bucket returns `n = 0` and `null` statistics;
- an IQR outlier is counted and reported; it is never dropped;
- samples below 30 observations are flagged `insufficient` but still published.

## Performance

| Property | Result |
|----------|--------|
| Full build (audit + analytics + 3 experiment fits) | **61.63 s** measured |
| Experiment fit times | HGB median 8.39 s, route holdout 7.69 s, quantile pair bounded similarly |
| Evidence size on disk | 868 KB (`artifacts/phase_26/`, incl. screenshots) |
| Experimental artifacts | 568 KB (`models/phase26/`) |
| API per-request work | JSON read (cached after first read) + filtering/sorting in memory |
| Full-corpus scans per request | none |
| Model loads per request | none |
| Prediction loops per request | none |
| Redis / new datastore | not used, not installed |

The service loads each artifact once per process (`TemporalIntelligenceService._cache`) and serves
filtered pages from it. Route pagination is bounded at 100, experiments at 50, and the frontend asks
for at most 50 routes. Frontend chart data is limited to the seven booking buckets and the six
airlines, so bundle and render cost stay bounded.

## Failure behaviour

- Missing artifact → `503` with the rebuild command; the dashboard shows its error state with retry.
- Unknown filter value → `404`.
- Invalid sort / combined filters → `422`.
- Empty route search → empty list and the UI empty state.
- No hidden mutation endpoint exists, so the evidence cannot be modified through the API.

Continue with `12_TEST_RESULTS.md`.
