# 08 — Forecast uncertainty

Implementation: `backend/app/ml/experiments/phase26/experiments.py` (quantile models and the
conformal study). Artifact: `models/phase26/calibration/conformal_v1.json`.
Endpoint: `GET /api/v1/temporal-intelligence/forecast-research`.

## Six things the engine keeps separate

| # | Concept | Phase 26 source |
|---|---------|-----------------|
| 1 | Historical observed distribution | `fare_distribution.json` — quantiles of recorded fares |
| 2 | Conditional fare estimate | `experiments.json` — HGB median model on recorded rows |
| 3 | Experimental forecast | none; no timestamp exists, so none is claimed |
| 4 | Prediction interval | Phase 25 served conformal interval, **unchanged**: Economy ±₹1,871.15, Business ±₹9,971.65 |
| 5 | Model uncertainty | MAE / RMSE / residual bias per experiment and per segment |
| 6 | Data sufficiency and OOD | Phase 25 evidence status and OOD flags, read-only |

## Quantile study (research, not served)

Two HistGradientBoosting quantile models (P10, P90) were fitted on the train split and measured once
on the untouched test split.

| Metric | Business | Economy | Overall |
|--------|----------|---------|---------|
| Nominal coverage | 80 % | 80 % | 80 % |
| Empirical coverage | 70.97 % | 75.20 % | **73.94 %** |
| Mean width | ₹16,840.50 | ₹3,680.21 | ₹7,603.78 |
| Median width | — | — | ₹3,892.18 |
| P90 width | — | — | ₹18,759.32 |
| Quantile crossings (P90 < P10) | — | — | 13 rows |

The band **under-covers** by 6.1 points overall and more in Business. That is a substantive finding,
not a rounding detail: an 80 % label on this band would be false. It is reported, not deployed.

## Conformal study (research, not served)

An additive split-conformal band was calibrated for the new median model:

- calibration set: validation split, n = 45,004, absolute residuals;
- evaluation: test split, n = 45,033, evaluated once;
- exchangeability between the two splits is assumed and stated (both are group-disjoint random
  samples of the same recorded corpus — there is no time order to respect).

| Level | Half-width | Empirical coverage |
|-------|-----------|--------------------|
| 80 % | ₹3,818.75 | 80.77 % |
| 90 % | ₹7,384.10 | 89.39 % |

This mirrors the Phase 25 methodology and lands close to nominal. It belongs to the **experimental**
model: the API does not serve it, and the prediction endpoint continues to return the Phase 3
calibration.

## Served intervals are untouched

| Cabin | Phase 3 conformal half-width | Phase 25 behaviour | Phase 26 |
|-------|------------------------------|--------------------|----------|
| Economy | ₹1,871.15 | served verbatim, `served-phase3-conformal` | unchanged |
| Business | ₹9,971.65 | served verbatim, `served-phase3-conformal` | unchanged |

No Phase 26 code path reads `models/phase26/calibration/`. The artifact exists for auditability of
the research and is listed in `models/`, not loaded at startup.

## What the user is told

- A quantile or conformal band is a **statistical summary**, not a guaranteed future fare range.
- The experimental band's measured coverage is shown next to its nominal level.
- The active interval's provenance (`served-phase3-conformal`) remains the only interval in the
  prediction response.
- Data sufficiency is shown as a count and an evidence label, never as a confidence percentage.

Continue with `09_DASHBOARD_AND_API.md`.
