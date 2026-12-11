# Phase 25.1 — Final Consistency & Reliability Audit

Status: **PASS** — with the documented limitations in
[09_REMAINING_LIMITATIONS.md](09_REMAINING_LIMITATIONS.md). No Phase 26 work was started.

This is a verification-only audit of Phase 25. Every number below was recomputed from the recorded
splits (`artifacts/phase_24/cache/prepared_phase24.joblib`) and the served Phase 3 model, or read
back from the artifact that produced it. Evidence: `artifacts/phase_25_1/`, produced by
`backend/scripts/phase25_1/audit_phase25_1.py` (read-only: it writes only to
`artifacts/phase_25_1/`).

## What was verified

| Area | Result |
| --- | --- |
| Model integrity | hash, size and canonical prediction match the approved baseline |
| Hyderabad–Bangalore sample counts | 1,450 all cabins and 979 Business are the **same population** (test split, same directional route); 1,450 = 979 Business + 471 Economy |
| HB metrics | MAE ₹15,057.34 (Business) and ₹10,503.19 (all cabins), bias +₹14,906.73 / +₹10,170.18, 97.96 % / 87.03 % over-prediction, coverage 7.76 % / 32.76 % — all reproduced exactly |
| Conformal reconciliation | Phase 3 artifact is authoritative and served; the ₹5,232 Business figure appears in no artifact; Phase 25 widths differ by ₹0.06 / ₹1.24 by quantile convention |
| Business coverage | 78.39 % is reproducible; driven by a validation→test residual level shift plus huge route-level spread, not by a handful of outliers |
| Reliability decisions | rules reproduce every label; the weak HB Business segment is LOW in service, API and UI; a favourable slice on a weak route now carries route-level context |
| API ↔ frontend | the reliability block now reports the served interval verbatim instead of a second, slightly different width |
| Regression | 526 backend passed / 14 skipped; 105 frontend passed; typecheck and build clean; ruff clean; Playwright unavailable |

## Corrections made in 25.1 (all with regression tests)

1. **Served-interval consistency (real bug).** The reliability block re-derived its bounds from the
   Phase 25 study (Economy ±₹1,871.09, Business ±₹9,970.41) while the prediction card showed the
   Phase 3 width (±₹1,871.15 / ±₹9,971.65). The same screen showed two intervals that differed by
   ₹0.06 / ₹1.24. The assessment now reports the predictor's bounds verbatim and labels the source
   (`served-phase3-conformal`), falling back to `phase25-calibration` only for direct calls without
   served bounds.
2. **Route context disclosure.** Four `route_airline_cabin` slices carry genuinely low error on
   documented weak routes (e.g. `Hyderabad-Bangalore|IndiGo|Economy`, MAE ₹626, n = 188) and are
   correctly `HIGH` for that slice. Nothing disclosed that the parent route is weak. Assessments now
   carry `route_context` (route, n, MAE, bias, category, `weak`) and the prediction panel prints a
   route-level warning when `weak` is true. Categories were **not** forced down: the slice evidence
   is real and the rule would have been artificial.
3. **Stale documentation.** Phase 25's API doc quoted ₹1,519.49–₹5,261.67 for the benchmark
   interval (actual ₹1,519.43–₹5,261.73), one sentence said "the fraud of a single cabin-level
   width", and the calibration table labelled the Phase 25 widths "served configuration". All three
   are corrected, with the served-versus-audit distinction stated explicitly.

## What was deliberately not changed

- The Phase 3 model, its conformal artifact and its hash.
- The Phase 25 evidence artifacts (segment categories, calibration study, OOD profile).
- Sample thresholds and decision constants.
- Any served metric: no number was adjusted to make a check pass.
- Experimental models under `models/phase25/` (still experimental, still never loaded by serving).

## Audit artifacts

| File | Contents |
| --- | --- |
| `model_integrity.json` | hash, size, canonical fare, served half-width, Phase 3 widths |
| `hb_population.json` | HB row counts per split, per cabin, directionality, recomputed metrics |
| `calibration_reconciliation.json` | Phase 3 vs Phase 25 widths, quantile conventions, differences |
| `business_coverage.json` | coverage at 80/90/95 %, trimmed and 2× diagnostics, per-route spread |
| `decisions_audit.json` | nine decision cases, weak-route slice scan, interval consistency, unreachable branches |
| `api_predict_{benchmark,hb_business,hb_economy}.json` | live API responses used in the verification |
| `hb_business_panel_1440.png` | browser capture of the LOW panel with the route warning |
