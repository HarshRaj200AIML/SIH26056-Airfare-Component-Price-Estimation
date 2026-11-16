# Phase 6 — Known Limitations

Two classes: **ML/data limitations inherited from Phases 2–3** (not fixable in Phase 6 without new
data) and **technical/product limitations** (fixable, tracked for Phase 7).

## 1. ML and data limitations

| # | Limitation | Consequence | What would fix it |
|---|---|---|---|
| M1 | The corpus has **no departure date** and **no booking timestamp**; `days_left` (1–49) is the only booking-window feature | Calendar, weekday, holiday and seasonality effects are **not modelled**; dates cannot be accepted as input | A dataset with real departure dates and booking timestamps |
| M2 | **No chronological (future-date) evaluation** is possible | No claim of forward-in-time accuracy. All metrics are group-disjoint random splits (train 210,116 / val 45,004 / test 45,033) | Time-ordered data + rolling-origin backtest |
| M3 | Model error is material: **test MAE ₹2,613.28**, MDAPE 11.77 %, R² 0.9531, p90 abs error ₹7,186.82, mean bias +₹297.78 | Fares are estimates with wide bands, not quotes | Better features (booking curve, competition), per-route models |
| M4 | Known weak route: **Hyderabad–Bangalore Business** has high error; the conformal half-width is **₹9,971.65 for Business** vs **₹1,871.15 for Economy** (measured coverage 78.39 % vs 83.42 %) | Business-class estimates on thin routes are unreliable, and Business coverage is slightly below the 80 % target | More Business-class data for thin routes, hierarchical modelling |
| M5 | The system shows **no live airline prices** and cannot: the data is a single 2022 collection window | It estimates historical fare levels; it is not a booking engine | A live fare feed/API (out of scope) |
| M6 | Conformal intervals are **model-error bounds**, not fare guarantees | 80 % nominal, 81.92 % measured coverage on the test split; individual predictions can fall outside | Recalibration on newer data; per-route Mondrian |
| M7 | SHAP values are **associational**, not causal | "Raises the estimate" is a statement about the model, not about airline pricing | Causal design with intervention data |

## 2. Technical and product limitations

| # | Limitation | Impact | Owner phase |
|---|---|---|---|
| T1 | **No user accounts.** One optional shared `API_KEY`; history is a single namespace | Any key holder sees all predictions; no per-user ownership (F4, HIGH) | Phase 7 |
| T2 | **Rate limiting is in-process**, per worker, reset on restart | Effective limit multiplies with workers; no global fairness (F5) | Phase 7 |
| T3 | **Single uvicorn worker** in the tested configuration | CPU-saturated (93 % of one core) at 50 users; p95 660 ms; 7 cores idle | Phase 7 |
| T4 | **No frontend container image**; compose covers API + PostgreSQL only | Deployment needs a separate static host or a new image | Phase 7 |
| T5 | **Docker build/runtime unverified** in this environment | Image correctness, volumes, restart policy, graceful shutdown unproven here | Phase 7 (on a Docker host) |
| T6 | **Cross-browser unverified** (Firefox/WebKit cannot launch) | Engine-specific layout/behaviour unknown | Phase 7 |
| T7 | **No CSP / security headers** at the app layer (F8) | Defence-in-depth gap; needs TLS/proxy | Phase 7 |
| T8 | **`pyarrow` 21.0.0 advisory** (PYSEC-2026-113, not imported by the API) | Offline data pipeline only | Phase 7 dependency PR |
| T9 | Same `<title>` on every route; no focus move on navigation | Accessibility weakness (2.4.2) for multi-page perception | Phase 7 |
| T10 | No model drift monitoring, no model registry, no canary | A degrading model would go unnoticed | Phase 7 |
| T11 | Frontend types are hand-written, not generated from OpenAPI | Drift possible (one instance found and fixed: D2) | Phase 7 codegen |
| T12 | No frontend coverage report; no visual regression snapshots | Coverage of UI logic is asserted behaviourally, not measured | Phase 7 |
| T13 | All prediction history rows are retained indefinitely; no retention policy | Privacy/unbounded growth | Phase 7 |

## 3. Explicitly out of scope (not limitations, just scope)

- Departure-date input: **must not be added** without retraining (see M1).
- Live fare lookup, seat availability, booking.
- Multi-language UI, offline/PWA support.

## 4. Honest statement on readiness

The system is functionally complete and behaves correctly under failure, but it is a **single-tenant
prototype**: no user isolation, no distributed rate limiting, no verified container image, and no
cross-browser evidence. Those are Phase 7 items, and none of them is hidden behind a passing test.
