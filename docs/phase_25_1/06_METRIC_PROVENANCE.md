# Phase 25.1 — Metric Provenance

Every number Phase 25 reports, with the population it is computed on and the artifact that carries
it. "Test" means the recorded Phase 3 test split (45,033 rows); "validation" means the 45,004-row
calibration split. No metric here is estimated, interpolated or transferred from another slice.

## Model and corpus

| Metric | Value | Population | Artifact | Producer |
| --- | --- | --- | --- | --- |
| Model SHA-256 | `da384bc6…bf6f4` | file bytes | `artifacts/phase_25/overview.json` → `active_model.sha256` | `build._verify_baseline` |
| Model size | 8,153,468 bytes | file | same | same |
| Dataset SHA-256 | `c27377aa…aaf7a3` | raw CSV | `artifacts/phase_25/overview.json` → `dataset.sha256` | Phase 24 `data.prepare` |
| Schema fingerprint | `71fbb77f…0b09a2` | feature schema | `overview.json` → `schema_fingerprint` | same |
| Split sizes | 210,116 / 45,004 / 45,033 | rows | `overview.json` → `split_counts` | same |
| Test MAE / RMSE | ₹2,613.2787 / ₹4,739.3159 | test | `overview.json` → `evaluation` | `metrics.metric_row` |
| Test P90 abs error | ₹7,186.82 | test | `overview.json` → `evaluation.p90_abs_error` | same |
| Test mean residual | +₹297.7814 | test | `evaluation.mean_residual` | same |
| Validation MAE | ₹2,773.1972 | validation | `overview.json` → `validation` | same |
| Canonical fare | ₹3,390.58 | one itinerary | `baseline.json` → `canonical_prediction` | `FarePredictor` |

## Reliability segments

| Metric | Value | Population | Artifact |
| --- | --- | --- | --- |
| Route MAE (all 30) | e.g. Delhi-Mumbai ₹2,451.92 | test, that route | `segments/route.json` |
| Route count | 30 | — | `overview.json` → `routes.total` |
| Weak routes | 4 | test | `overview.json` → `routes.weak_routes` |
| Segment counts (8 dims) | 6 / 6 / 30 / 6 / 2 / 160 / 60 / 210 | test groups | `overview.json` → `segments.counts` |
| Evidence bucket | insufficient/limited/moderate/strong | segment n | `segments/*.json` → `evidence_status` |
| Category | HIGH/MODERATE/LOW/INSUFFICIENT_EVIDENCE | segment | `segments/*.json` → `reliability_category` |

## Hyderabad–Bangalore

| Metric | Value | Population | Artifact |
| --- | --- | --- | --- |
| n | 1,450 | test, route, all cabins | `hyderabad_bangalore.json` → `all_cabins.n` |
| MAE | ₹10,503.1901 | same | `all_cabins.mae` |
| Bias | +₹10,170.1763 | same | `all_cabins.mean_residual` |
| Coverage | 32.76 % | same, 80 % cabin widths | `all_cabins.coverage_pct` |
| n (Business) | 979 | test, route, Business | `business.n` |
| MAE (Business) | ₹15,057.3366 | same | `business.mae` |
| Bias (Business) | +₹14,906.7263 | same | `business.mean_residual` |
| Over-prediction | 97.96 % (displayed 98.0 %) | same | `business.overprediction_pct` |
| Coverage (Business) | 7.76 % | same | `business.coverage_pct` |
| Train / val / test rows | 4,901 / 1,503 / 1,450 | route | `artifacts/phase_25_1/hb_population.json` |

## Calibration

| Metric | Value | Population | Artifact |
| --- | --- | --- | --- |
| Economy width 80 % | ₹1,871.09 (served ₹1,871.15) | validation residuals | `models/phase25/calibration/conformal_v1.json`, `models/phase3/conformal.json` |
| Business width 80 % | ₹9,970.41 (served ₹9,971.65) | validation residuals | same |
| Economy coverage 80 % | 83.42 % | test (n = 31,607) | `calibration.json` → `study.by_cabin.Economy…coverage` |
| Business coverage 80 % | 78.39 % | test (n = 13,426) | same |
| Corpus coverage 80 % | 81.92 % | test (n = 45,033) | `overview.json` → `evaluation.coverage_pct` |
| 90 / 95 % widths | see reconciliation | validation | `calibration.json` → `study` |
| Calibration rows | 13,792 Business, 31,212 Economy | validation | `study.by_cabin.*.n_calibration` |

**Mean-width fields are not interchangeable**: Phase 3's `coverage_by_cabin.*.mean_width_inr`
measures emitted bounds (with the lower bound clamped at ₹1); the Phase 25 study reports
`2 × half_width`. Compare nominal widths, not mean widths. Corpus mean width is ₹8,571.59 under the
Phase 25 definition and ₹8,571.21 under the Phase 3 definition (clamping).

## OOD profile

| Metric | Value | Population | Artifact |
| --- | --- | --- | --- |
| Airline vocabulary | 6 | train | `ood_profile.json` → `categories.airline` |
| Route vocabulary | 30 | train | `categories.route` |
| Route+airline pairs | 176 (4 rare) | train | `counts.route_airline` |
| Duration band | 80 – 1,715 min (p01–p99) | train | `numeric.duration_minutes` |
| days_left band | 2 – 49 (p01–p99) | train | `numeric.days_left` |

## Decisions and fallbacks

| Metric | Value | Source |
| --- | --- | --- |
| Category | derived, not stored separately for predictions | `decisions.reliability_decision` |
| Global MAE used in the 1.5× rule | ₹2,613.2787 | `overview.json` → `evaluation.mae` |
| Weak-error limit | ₹3,919.92 | 1.5 × global MAE |
| Bias limit | 0.5 × segment MAE | `MATERIAL_BIAS_RATIO` |
| Fallback outcome | one of six | `decisions.fallback_decision` |
| Route context | route n / MAE / bias / category / weak | `segments/route.json` (Phase 25.1) |

## Where each surface reads from

| Surface | Reads |
| --- | --- |
| `/api/v1/reliability/overview` | `overview.json`, `conformal_v1.json`, `hyderabad_bangalore.json` |
| `/api/v1/reliability/routes` | `segments/route.json` |
| `/api/v1/reliability/routes/{s}/{d}` | `segments/route.json`, `route_cabin`, `route_airline`, `conformal_v1.json` |
| `/api/v1/reliability/airlines` / `cabins` | `segments/airline.json` / `segments/cabin.json` |
| `/api/v1/reliability/calibration` | `conformal_v1.json` |
| `/api/v1/reliability/ood-status` | `ood_profile.json` |
| `/api/v1/reliability/segments` | `segments/<dimension>.json` |
| `POST /api/v1/predict` → `reliability` | the same segment JSON, plus the served bounds from the predictor |
| `/route-reliability` | those endpoints |
| `/results` reliability panel | the prediction's `reliability` block |
