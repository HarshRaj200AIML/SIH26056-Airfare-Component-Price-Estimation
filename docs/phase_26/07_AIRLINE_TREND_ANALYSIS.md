# 07 — Airline trend analysis

Implementation: `analytics.airlines()` and `margin_label()`.
Evidence: `artifacts/phase_26/airlines.json`, `/api/v1/temporal-intelligence/airlines`.

## Coverage

Six carriers, 300,153 observations:

| Airline | n | Median (pooled) | P25 | P75 | Routes served |
|---------|---|-----------------|-----|-----|---------------|
| Vistara | 127,859 | ₹15,543 | ₹6,412 | ₹55,377 | 30 |
| Air India | 80,892 | ₹11,520 | ₹5,623 | ₹45,693 | 30 |
| IndiGo | 43,120 | ₹4,453 | ₹3,219 | ₹6,489 | 30 |
| Go First | 23,173 | ₹5,336 | ₹4,205 | ₹6,324 | 30 |
| AirAsia | 16,098 | ₹3,276 | ₹2,361 | ₹4,589 | 30 |
| SpiceJet | 9,011 | ₹5,654 | ₹4,197 | ₹7,412 | 30 |

Pooled medians are **not** a fair airline comparison: Vistara and Air India carry 93,487 Business
rows between them, while four carriers have no Business rows at all. The service therefore computes
a within-cabin median and labels each comparison against the corpus median **for that cabin**, with a
±10 % "similar" band and the 30-observation minimum.

## Within-cabin comparison

| Airline | Cabin | n | Median | Label |
|---------|-------|---|--------|-------|
| Vistara | Economy | 67,270 | ₹6,461 | higher historical median |
| Vistara | Business | 60,589 | ₹56,588 | similar |
| Air India | Economy | 47,994 | ₹6,082 | similar |
| Air India | Business | 32,898 | ₹49,613 | similar |
| IndiGo | Economy | 43,120 | ₹4,453 | lower historical median |
| Go First | Economy | 23,173 | ₹5,336 | similar |
| AirAsia | Economy | 16,098 | ₹3,276 | lower historical median |
| SpiceJet | Economy | 9,011 | ₹5,654 | similar |

Reference medians: Economy ₹5,772, Business ₹53,164.

Because four carriers serve only Economy, their overall label is `mixed_by_cabin` rather than a
misleading pooled statement.

## Airline booking-window curves

Every airline has its own seven-bucket median curve in the artifact, available to the dashboard while
the airline filter is active. Sample counts travel with the curve.

## Sample adequacy

All six carriers exceed 9,000 observations, so no airline label is `insufficient_evidence` at the
airline level. Thin segments do appear at cabin level (IndiGo, Go First, AirAsia and SpiceJet have
zero Business rows); those entries are explicitly `insufficient_evidence` with `n = 0` and `median =
null`, never a fabricated fare.

## Guardrails enforced

- No statement that an airline is cheaper in general; labels are `lower/higher/similar recorded
  median`, not rankings of value.
- No inference about service quality, punctuality, safety or reliability of the airline itself. The
  reliability column refers to *model error for that airline's rows*, not to the carrier.
- No pooled ranking across different route and cabin mixes.
- No claim that an airline's fares will move.

Continue with `08_FORECAST_UNCERTAINTY.md`.
