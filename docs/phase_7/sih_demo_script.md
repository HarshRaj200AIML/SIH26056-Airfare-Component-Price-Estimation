# SIH Live Demo Script (4 minutes)

**Goal:** show a real prediction, a real explanation, a real interval and a real history — from the
running application, with no mock data.

## 0. Pre-demo checklist (do this 10 minutes before)

- [ ] Staging/known-good stack is up: `bash qa/start_staging.sh status` → `api: up`, `web: up`
- [ ] `curl -fsS <web>/api/v1/model-info` returns `phase3-v1.0.0`
- [ ] Browser has exactly two tabs open: the app, and these screenshots as fallback
      (`docs/phase_7/screenshots/`, `docs/phase_6/screenshots/`)
- [ ] Zoom 110 %, window 1440×900, notifications off, no personal tabs
- [ ] API key for history already saved in the browser (History → "History access" → save key)
      **or** skip the history step if the key was not provisioned
- [ ] Backend log tail open in a second terminal for the "request id" moment
- [ ] Timer visible; rehearse once end-to-end

If the internet or the host dies: switch to screenshots, keep narrating, never click refresh on stage.

## Primary demo input (memorise these)

| Field | Value |
|---|---|
| Airline | IndiGo |
| Cabin | Economy |
| Origin | Delhi |
| Destination | Mumbai |
| Duration | 2.17 hours |
| Stops | Non-stop (`zero`) |
| Days left | 15 |

**Expected output (verify before presenting):** fare **₹3,390.58**, interval **₹1,519.43 – ₹5,261.73**,
80 % target / 81.92 % measured coverage, model `phase3-v1.0.0`, persisted **YES**.

> The exact fare is deterministic for this input on `phase3-v1.0.0`. If a different fare appears, the
> model or its config changed — say so and show the model card, do not improvise a number.

Business contrast input (use only if asked): Mumbai → Delhi, Vistara, Business, 2.1 h, non-stop, 7 days
→ **₹32,143.45**, visibly wider interval.

## 1. The problem (0:00–0:20)

> "Seven inputs. A fare a traveller can inspect. This is not a booking engine — it is a historical
> estimator with an explicit error band."

## 2. Dashboard (0:20–0:45)

- Point at the **API online** badge: "this is a live health probe, not a static label."
- Point at the model badge: **Random Forest · phase3-v1.0.0**.
- One sentence on the three pillars: estimate, interval, explanation.

## 3. Run the prediction (0:45–1:30)

1. Click **Estimate a fare**.
2. Fill the seven fields in order (narrate: "these options come from the model's own schema, not a
   hardcoded list").
3. Click **Estimate**.
4. On the result page: fare **₹3,390.58**, then the interval **₹1,519 – ₹5,262**.
   > "80 % nominal coverage; on the held-out test split the measured coverage was 81.92 %."
5. Point at the disclaimer and the **Stored in history: YES** badge.

## 4. Interval, honestly (1:30–2:00)

> "This band is a model-error band from conformal calibration, not a fare guarantee. Business class gets
> a much wider band — about ₹9,972 half-width — because Business fares really are more variable."

## 5. Explainability (2:00–2:45)

1. Click **Explain this estimate**.
2. Show the table (12 contributions) and the chart.
3. Read the reconciliation line aloud: `₹21,047.50 + … = ₹3,390.58 ✓ matches the estimate`.
   > "Base value plus contributions reconstructs the estimate exactly. That is asserted in our tests."
4. Point at the caveat: "these are model attributions, not causal effects."

## 6. History (2:45–3:15)

1. Open **History** — newest row is the prediction just made.
2. Open the row: stored record with interval and model version.
3. Optional: show that history requires the shared key (401 without it) — it is the documented
   single-tenant limitation.

## 7. Engineering proof (3:15–3:50)

- **Model card** page: MAE ₹2,613.28, R² 0.9531, dataset 300,153 rows, interval method.
- **API status** page: health `ok`, readiness `ready`, database `postgresql`.
- Optionally show one JSON log line with the same `request_id` as the response — "every request is
  traceable end to end."

## 8. Limitations + close (3:50–4:00)

> "No departure dates in the data, so no future-date claim. Known weak route: Hyderabad–Bangalore
> Business. It estimates historical patterns — it does not show live prices. Next: live fare feed behind
> the same API, per-user accounts, chronological retraining."

## Failure fallbacks

| Failure | Do this |
|---|---|
| Page won't load | Show `smoke-01-dashboard.png`, narrate the same beats |
| Prediction 503 / long spinner | Say "model unavailable is an explicit state, not a hang", show `smoke-03-results.png` |
| History 401 | "That is the shared-key requirement; here is the behaviour" — move on |
| Projector/browser dies | Switch to `docs/phase_6/e2e_test_report.md` screenshots and the API response captured there |
| Judge interrupts mid-demo | Pause, answer, then resume at the next numbered beat |

## Post-demo artefact to hand over

`docs/phase_7/live_smoke_test_report.md` (URL, timestamp, results, timings) plus the screenshots folder.
