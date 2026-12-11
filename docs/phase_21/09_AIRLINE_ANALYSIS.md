# 09 — Airline Analysis

## Coverage

Six airlines have recorded test-split rows for both models. The dashboard shows all six, without making claims about airline pricing strategy.

| Airline | Test rows | Original MAE | HGB MAE | Difference | Better |
|---|---:|---:|---:|---:|---|
| AirAsia | 2,920 | ₹1,074.41 | ₹1,204.86 | +12.14% | Original |
| SpiceJet | 1,381 | ₹1,325.89 | ₹1,443.35 | +8.86% | Original |
| IndiGo | 7,696 | ₹1,205.33 | ₹1,299.64 | +7.82% | Original |
| Go First | 3,314 | ₹1,253.92 | ₹1,281.46 | +2.20% | Original |
| Vistara | 17,286 | ₹3,861.21 | ₹3,793.61 | −1.75% | HGB |
| Air India | 12,436 | ₹2,616.51 | ₹2,485.36 | −5.01% | HGB |

HGB is better on 2 of 6 airlines and worse on 4. Four of the six have more than 1,000 test rows; no row in this set is marked small-sample. The UI still implements the warning threshold for any future evidence set.

## What this does and does not mean

- It measures model error on historical test rows grouped by airline.
- It does not mean HGB understands airline pricing behaviour better or worse.
- It does not imply a recommendation to book a particular airline.
- Differences can be confounded by route, cabin, duration and fare distribution within each airline.

The dashboard repeats the first two points in the section description.

## UI behaviour

Search, sort, order and pagination match the route table. The “better” badge is text (`Original`, `Candidate`, `Tie`), and the difference column carries a signed percentage. Colour adds emphasis but is not the only signal.

## Source evidence

- `artifacts/phase_20/segment_metrics.csv` (`segment=airline`)
- API snapshot: `artifacts/phase_21/evidence/airlines.json`
