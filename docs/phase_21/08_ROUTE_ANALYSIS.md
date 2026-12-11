# 08 — Route Analysis

## Coverage

Phase 20 recorded 30 route segments with both the active Original Random Forest and HistGradientBoosting. The dashboard shows exactly those 30 rows; it does not invent a route that is absent from `segment_metrics.csv`.

Across the 30 routes:

- HGB has lower MAE on 15 routes.
- HGB has higher MAE on 15 routes.
- Every row is test-split evidence, not a live fare comparison.

## Largest HGB regressions

| Route | Test rows | Original MAE | HGB MAE | Difference |
|---|---:|---:|---:|---:|
| Delhi–Hyderabad | 1,179 | ₹3,274.22 | ₹3,766.53 | +15.04% |
| Kolkata–Chennai | 1,263 | ₹1,338.92 | ₹1,813.85 | +35.47% |
| Delhi–Chennai | 1,432 | ₹2,191.76 | ₹2,609.91 | +19.08% |

## Largest HGB improvements

| Route | Test rows | Original MAE | HGB MAE | Difference |
|---|---:|---:|---:|---:|
| Hyderabad–Bangalore | 1,450 | ₹10,503.19 | ₹9,136.10 | −13.02% |
| Chennai–Hyderabad | 485 | ₹4,173.05 | ₹3,801.45 | −8.90% |
| Hyderabad–Mumbai | 1,635 | ₹3,250.30 | ₹2,936.86 | −9.64% |

## Documented weakness

The **Hyderabad–Bangalore** route is highlighted. Both models have very large errors there:

- Original Random Forest test MAE: **₹10,503.19**.
- HGB test MAE: **₹9,136.10**.
- The Phase 20 residual evidence also records the Hyderabad–Bangalore **Business** segment as a weak segment, with both models over-predicting by roughly ₹12.8k–₹14.9k.

The dashboard does not present this as a route recommendation; it is a model-error disclosure.

## UI behaviour

- Search is case-insensitive and operates on the route label.
- Sorting supports route, samples, original MAE, candidate MAE, difference and better model.
- Order toggles ascending/descending.
- Page size is 8 with previous/next; the API caps at 100.
- A row with fewer than 50 test rows is marked `small sample`; in this evidence set the smallest recorded route sample is 485, so no route currently carries that warning. Airline/cabin rows follow the same rule.
- Positive difference means HGB is worse; negative means HGB is better. The better-model badge states the winner in words.

## Source evidence

- `artifacts/phase_20/segment_metrics.csv` (`segment=route_id`)
- API snapshot: `artifacts/phase_21/evidence/routes.json`
- E2E search for `Hyderabad-Bangalore` in `qa/e2e/model-evaluation.spec.ts`
