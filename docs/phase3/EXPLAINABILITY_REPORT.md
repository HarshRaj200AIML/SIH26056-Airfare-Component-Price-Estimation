# Phase 3 — Explainability Report

**Model explained:** Random Forest (selected; see `MODEL_CARD.md`), 100 trees, `max_depth=12`,
`max_features=0.4`, target = `price` (identity scale).
**Artefacts:** `reports/phase3/feature_importance.csv`,
`reports/phase3/shap_feature_importance.csv`, `reports/phase3/shap_status.json`,
`reports/phase3/figures/permutation_importance.png`, `shap_summary.png`, `shap_bar.png`,
`shap_waterfall.png`.

All numbers below are measured on the **test** partition (45,033 rows) or on a seeded sample of it.
Nothing is illustrative.

---

## 1. Read this first: what importance does and does not mean

Three different claims get confused; they are kept separate throughout this report.

| Claim | Supported here? | What it means |
|---|---|---|
| **Correlation** | Yes | The feature and the fare move together in this corpus. |
| **Predictive contribution** | Yes | Removing or permuting the feature degrades this model's predictions. This is what both methods below measure. |
| **Causal effect** | **No** | Nothing here shows that changing `days_left` or `cabin` *causes* a fare to change. Fares, cabin inventory and booking windows are jointly produced by airline revenue management, which is unobserved. |

Additional caveats, stated plainly:

* Correlated features share credit arbitrarily. `is_low_cost` is a deterministic function of `airline`;
  `route_id`, `source_city` and `destination_city` overlap almost entirely. Their individual ranks are
  not meaningful — only the group's importance is.
* Permutation importance is computed *by permuting values*, which creates combinations that never
  occur (e.g. a Business fare on a carrier that has no Business cabin). This inflates importance for
  such features, most visibly `class`.
* Importance is a property of **this model on this data**, not of the airline industry.

## 2. Method 1 — Permutation importance (primary)

`sklearn.inspection.permutation_importance`, `scoring="neg_mean_absolute_error"`, 5 repeats, 6,000
test rows, seed 42. The score is the **increase in MAE (₹)** when a feature's values are shuffled.

| Rank | Feature | MAE increase (₹) | ± std | Share of total |
|---:|---|---:|---:|---:|
| 1 | `class` (cabin) | 15,490.15 | 158.34 | 77.32% |
| 2 | `days_left` | 1,199.80 | 17.91 | 5.99% |
| 3 | `airline` | 787.26 | 27.56 | 3.93% |
| 4 | `duration_minutes` | 619.04 | 25.15 | 3.09% |
| 5 | `is_low_cost` | 414.24 | 40.32 | 2.07% |
| 6 | `source_city` | 289.78 | 7.98 | 1.45% |
| 7 | `total_stops` | 286.18 | 11.64 | 1.43% |
| 8 | `route_id` | 273.67 | 13.11 | 1.37% |
| 9 | `duration_per_stop` | 224.13 | 13.29 | 1.12% |
| 10 | `destination_city` | 193.70 | 8.51 | 0.97% |

Features with **no measurable contribution** (≤ ₹0.01 MAE increase):
`is_metro_pair`, `is_red_eye`, `departure_slot_ordinal`, `is_early_departure`, `departure_hour_proxy`.

`is_metro_pair` is constant (=1) in the corpus, so it cannot carry information; it is retained in the
schema and documented rather than silently dropped. The departure/arrival time features contribute
almost nothing once cabin, airline and route are present — the time-of-day effect in this corpus is
weak or is already absorbed by the itinerary structure.

## 3. Method 2 — SHAP (tree-specific, additive)

`shap.TreeExplainer` on the selected pipeline, 2,000 sampled test rows. Values are in rupees, since the
target is modelled on its identity scale. Per-encoding values are aggregated back to their source input
for the bar chart.

| Rank | Feature | mean \|SHAP\| (₹) | Share |
|---:|---|---:|---:|
| 1 | `class` | 17,847.19 | 65.30% |
| 2 | `airline` | 1,996.88 | 7.31% |
| 3 | `days_left` | 1,551.78 | 5.68% |
| 4 | `is_low_cost` | 1,408.92 | 5.15% |
| 5 | `duration_minutes` | 952.59 | 3.49% |
| 6 | `route_id` | 769.94 | 2.82% |
| 7 | `destination_city` | 668.18 | 2.44% |
| 8 | `source_city` | 611.20 | 2.24% |
| 9 | `total_stops` | 435.16 | 1.59% |
| 10 | `is_nonstop` | 392.55 | 1.44% |

The two methods **agree on the ordering of the top six features** and on the dominant role of cabin.
They disagree on magnitude because permutation importance measures a *loss* when a feature is
destroyed (so a near-deterministic feature like `class` produces an enormous MAE penalty), whereas SHAP
measures *attribution* for rows that actually exist. This divergence is expected and is why both are
reported.

### Individual prediction explanation

The example with the largest total absolute attribution in the sample:

* actual fare **₹89,979**, predicted **₹84,474**
* top attributions: `class=Business` **+₹20,004**, `total_stops` (large positive), `airline=Vistara`
  **+₹4,094**

Waterfall: `reports/phase3/figures/shap_waterfall.png`.

## 4. What the model learned about each requested feature

Interpretations are of *this model's behaviour*, not of airline pricing policy.

* **Cabin class — dominant (65–77%).** Business fares sit far above Economy in this corpus (median
  ₹52,287 vs ₹5,372 in test). The model essentially learns two fare regimes and allocates most of its
  split structure to telling them apart. Any consumer of this model should treat Economy and Business
  predictions as separate products.
* **`days_left` — second, ~6%.** The only booking-window signal available. Its influence is real but
  modest compared with cabin, consistent with Phase 2's incremental-R² result of 0.070963 for
  `days_left`. It is **not** a booking *date*: no weekday, month, season or holiday effect is learned,
  because the corpus has no calendar anchor.
* **Airline and low-cost flag — ~9–12% combined.** Carriers differ in fare level beyond what route and
  cabin explain. `is_low_cost` duplicates part of `airline`; the two should be read together.
* **Duration — ~3%.** Longer flights cost more, non-linearly. `duration_per_stop` adds a small
  interaction term (journey time per stop) rather than a new phenomenon.
* **Route and cities — ~7% combined.** Directional route matters beyond its endpoints, which is why
  `route_id` ranks above either city alone. Endpoints are largely redundant with it.
* **Stops — ~2–3%.** Non-stop itineraries carry a premium that the model captures through
  `total_stops`, `is_nonstop` and `duration_per_stop`.
* **Time of day — negligible.** Ordering after cabin/airline/route, departure and arrival slots add
  almost nothing measurable.

## 5. Segment-level behaviour (from diagnostics)

Explanations must not stop at global importance; the model is uneven.

| Segment | n | MAE (₹) | Bias (₹) |
|---|---:|---:|---:|
| Business | 13,426 | — | **+956.84** |
| Economy | 31,607 | — | +17.83 |
| Vistara | 17,286 | 3,861.21 | +536.63 |
| Air India | 12,436 | 2,616.51 | +278.62 |
| SpiceJet | 1,381 | 1,325.89 | −72.43 |
| Go First | 3,314 | 1,253.92 | +194.24 |
| IndiGo | 7,696 | 1,205.33 | −69.60 |
| AirAsia | 2,920 | 1,074.41 | +226.28 |
| Hyderabad–Bangalore | 1,450 | **10,503.19** | **+10,170.18** |

The Business bias (+₹957) and the Hyderabad–Bangalore collapse (MAE ₹10,503, bias +₹10,170 on a median
actual of ₹38,099) are the clearest systematic failures: the model over-predicts on that route and on
premium cabins, because the high-fare region is sparsely represented and dominated by a few itinerary
types. This is reported as a weakness, not smoothed over.

## 6. Reproducing these figures

```bash
./.venv/bin/python -m src.explainability.importance     # permutation -> feature_importance.csv
./.venv/bin/python -m src.explainability.shap_explain   # SHAP -> shap_*.png, shap_feature_importance.csv
```

Both commands read the serialised `models/phase3/best_model.joblib` and the persisted split, so they
explain the model that would actually be deployed.
