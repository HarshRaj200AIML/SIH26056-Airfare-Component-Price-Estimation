# SIH Final Presentation — Outline (13 slides, 10-minute slot)

Judging reality: 10 minutes presenting + Q&A. Assume **40 s per slide**, one slide for the live demo.
Every number below is measured in this repository — no adoption, revenue or partnership claims anywhere.

---

### Slide 1 — Title & team
- SIH26056 · Airfare Component Price Estimation
- One-line promise: *"A fare estimate you can interrogate — with an honest error band."*
- Team names, roles (ML / backend / frontend / QA), institution.
- **Say:** what the system does, in one sentence, and what it does *not* do (no live prices).

### Slide 2 — Problem
- Domestic fares swing with route, carrier, cabin, stops, duration and how early you book.
- Travellers and planners have no transparent way to know what a route *should* cost.
- The SIH statement asks for fare estimation from available trip features.

### Slide 3 — Why it is hard (motivation)
- Public data has **no departure date / booking timestamp** → seasonality is unlearnable.
- Fares are heavy-tailed; a single average is useless.
- Any estimate without an uncertainty statement is misleading.
- These constraints define the design, not excuses after the fact.

### Slide 4 — Proposed solution
- Inputs (7) → estimate + interval + explanation + auditable history.
- Three pillars: **accuracy** (Random Forest), **honesty** (conformal intervals), **transparency** (SHAP).
- Delivered as a web application with a documented API.

### Slide 5 — System architecture (diagram)
- React SPA → same-origin `/api` → FastAPI (2 workers) → PostgreSQL; model artefact pinned by version.
- Call out: request IDs, readiness probes, graceful degradation when the DB is down.

### Slide 6 — Dataset & preprocessing
- 300,153 rows × 12 columns, CC0 licence, SHA-256 verified.
- 42 engineered columns, 20 model features, group-disjoint split 210,116 / 45,004 / 45,033.
- Quality: 0 missing cells, 0 exact duplicates; two structural gaps named explicitly.

### Slide 7 — Feature engineering
- Booking window (`days_left` 1–49) is genuinely informative: incremental R² 0.071; fares rise as
  departure approaches (ρ ≈ −0.55 within itinerary).
- Route, carrier, cabin, stops, duration and derived ratios (`duration_per_stop`, `is_nonstop`,
  `is_low_cost`).

### Slide 8 — Model comparison
- 11 candidates compared on **validation** MAE; test touched once.
- Random Forest selected; LightGBM competitive but second.
- Show the ranking table, name the failure modes of linear baselines.

### Slide 9 — Evaluation
- Test MAE **₹2,613.28**, RMSE ₹4,739.32, R² **0.9531**, MDAPE 11.77 %, p90 abs error ₹7,186.82.
- Bias +₹297.78 — the model over-estimates slightly on average; say it.
- Weak route: Hyderabad–Bangalore Business.

### Slide 10 — Explainable AI + intervals
- SHAP per prediction; additivity verified (base + Σ contributions = estimate, Δ ≤ ₹0.05).
- Conformal intervals, Mondrian by cabin: 80 % nominal → **81.92 %** measured.
- Business half-width ₹9,971.65 vs Economy ₹1,871.15 — uncertainty is visible, not hidden.

### Slide 11 — Live demo (or screenshots if the network fails)
- Dashboard → Predict (Delhi→Mumbai, IndiGo, Economy, non-stop, 15 days) → **₹3,390.58**
  [₹1,519 – ₹5,262] → Explain (12 contributions) → History.
- Fallback: the same screens as saved screenshots (`docs/phase_6/screenshots/`,
  `docs/phase_7/screenshots/`) plus the recorded API response.

### Slide 12 — Engineering quality
- 262 tests (Phase 6) + 114 backend after Phase 7 additions; 41/41 API contract checks; 5 browser journeys.
- PostgreSQL 16 verified (migrations, constraints, concurrency, rollback).
- Performance: p50 **35 ms** prediction, **72 req/s** at 50 users with 0 errors on one core.
- Accessibility: axe 0 violations after fixing 109 contrast nodes; keyboard + chart text equivalents.
- CI: lint, tests, PostgreSQL service, frontend build, Docker build gate.

### Slide 13 — Limitations, roadmap, impact
- Limitations: no departure date → no future-date claim; historical estimates only; thin Business routes;
  single-tenant history.
- Roadmap: live fare feed, user auth, Redis rate limiting, chronological retraining, drift monitoring.
- Impact framing: **decision support and transparency**, not price guarantees. No adoption metrics exist.

---

## Timing plan

| Segment | Slides | Time |
|---|---|---|
| Problem + motivation | 2–3 | 1:20 |
| Solution + architecture | 4–5 | 1:20 |
| Data + features | 6–7 | 1:20 |
| Modelling + evaluation | 8–9 | 1:30 |
| Explainability + intervals | 10 | 1:00 |
| Demo | 11 | 1:30 |
| Engineering quality | 12 | 1:00 |
| Limitations + close | 13 | 0:40 |
| **Total** | | **≈ 10:00** |

## Delivery rules for the team

1. One number per slide that the presenter can defend under questioning.
2. Always pair a metric with its split ("on the 45,033-row held-out test split").
3. Never say "accurate" without the MAE; never say "range" without "model-error bounds".
4. If a judge asks something unmeasured, answer "we did not measure that" — it is stronger than guessing.
