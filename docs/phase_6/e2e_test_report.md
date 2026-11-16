# Phase 6 — End-to-End User Journey Report

Browser: **Chromium via the Cloud browser panel** (see `accessibility_report.md` for why local
Playwright engines could not launch). Every assertion below is read from the live UI, the intercepted
network response, or both. Evidence: `docs/phase_6/screenshots/`, raw JSON in
`docs/phase_6/evidence/responsive.json` and `accessibility_manual.json`.

Stack under test: React 19 + Vite dev server (:3000) → `/api` proxy → FastAPI on **PostgreSQL**
(:8010), model `phase3-v1.0.0`.

---

## Journey 1 — Prediction (PASS)

| Step | Assertion | Result |
|---|---|---|
| Dashboard loads | heading, recent estimates, model badge | ✅ |
| Sidebar → Predict | route + form renders from catalogs API | ✅ |
| Fill 7 fields | every select populated from `/airlines`, `/routes`, `/cabins`, `/stops` | ✅ |
| Submit | captured real `POST /api/v1/predict` → **200** | ✅ |
| Result page | fare **₹3,390.58** (identical to API body) | ✅ |
| Interval | ₹1,519.43 – ₹5,261.73, 80 % target, 81.92 % measured coverage shown | ✅ |
| Disclaimer | "model-error bounds from split conformal prediction…" visible | ✅ |
| Model version | `phase3-v1.0.0` shown | ✅ |
| Route echo | "Delhi → Mumbai", IndiGo, Economy, Non-stop | ✅ |
| Persistence | "Stored in history" badge = YES; row #57 present in `/history` | ✅ |
| Console | **0 console errors, 0 page errors** | ✅ |

Screenshots: `j1-01-dashboard.png`, `j1-02-form-filled.png`, `j1-03-results.png`.

## Journey 2 — Explainability (PASS)

| Step | Assertion | Result |
|---|---|---|
| "Explain this estimate" from results | navigates to `/explain` and posts to `/api/v1/predict/explain` → **200** | ✅ |
| SHAP contributions | 12 rows for the form-submitted request (the form also sends optional departure/arrival slot values; posting only the 7 core fields returns 8 — verified with curl, deterministic) | ✅ |
| Chart | 12 bars rendered, symmetric around the baseline reference line | ✅ |
| Contribution table | same 12 features, each with input value, signed ₹, direction, share % | ✅ |
| Reconstruction | page prints `₹21,047.50 + ₹1,868.51 − ₹19,053.23 = ₹3,862.78 ✓` | ✅ |
| Additivity tolerance | API-level Δ = **₹0.00** (tolerance asserted ≤ ₹0.05) | ✅ |
| Methodology | served methodology text rendered verbatim | ✅ |
| Caveat | "not causal" wording present | ✅ |
| Console | 0 errors | ✅ |

Screenshot: `j2-01-explain.png`.

## Journey 3 — History (PASS)

| Step | Assertion | Result |
|---|---|---|
| List | 25 rows, range label `1–25 of 56 records` at the time of the run | ✅ |
| Row content | `#57 · Delhi → Mumbai · Non-stop · IndiGo · ECONOMY · 15 · ₹3,391 · ₹1,519 – ₹5,262 · 26 ms` | ✅ |
| Page size 10 | table shows 10 rows; `Next` enabled | ✅ |
| Pagination | URL `?limit=10&offset=10`, different first row | ✅ |
| Detail dialog | opens on click / deep link; shows record, interval, "only the stored prediction is shown" | ✅ |
| Invalid id `/history/99999999` | error panel with "Try again" (backend 404 `NOT_FOUND`) | ✅ |
| API key | saved to `localStorage.sih26056.apiKey`, sent as `X-API-Key` on history requests only | ✅ |
| Escape | drawer closes (after the D6 fix) | ✅ |

Screenshots: `j3-01-history.png`, `j3-02-history-page2.png`, `j3-03-history-detail.png`,
`j3-04-history-invalid-id.png`, `j3-05-drawer-closed-escape.png`.

> Note: after load testing the same database holds 2,111 rows; the counts above are from the journey
> run itself.

## Journey 4 — Error handling (PASS)

| Scenario | How it was made real | Observed |
|---|---|---|
| Backend unreachable | `bash qa/restart_api.sh down` | `/predict`: "Catalogs could not be loaded", form still usable; `/status`: "API is unreachable", pill **API offline**; `/history`: error + retry. Screenshots `j4-05`, `j4-06`, `j4-07` |
| Database unavailable | `bash qa/restart_api.sh nodb` (real 503 from `/ready`, `degraded` health) | `/history`: "Prediction history is disabled on this deployment" + retry; `/status`: **degraded**, database **unavailable**, readiness **not ready** with per-check rows; a prediction still succeeds (**₹3,862.78**, HTTP 200) and the result page shows **Not stored** + "could not write it to prediction history". Screenshots `j4-08`, `j4-09`, `j4-10` |
| Empty history | `bash qa/restart_api.sh emptydb` (fresh migrated SQLite, `total: 0`) | "No estimates recorded yet" + "Create the first estimate" CTA. `j4-11` |
| Invalid form | submit with no selections | field-level errors, `aria-invalid="true"`, stays on `/predict`. `j4-01` |
| Cross-field rule | origin == destination | "Destination must differ from the origin city". `j4-02` |
| API timeout | request delayed 26 s through the proxy, axios 20 s timeout | timeout message, submit re-enabled, stayed on `/predict`. `j4-03` |
| Malformed server response | 200 with `{"prediction": null}` | **before fix:** blank page on `/results`; **after fix:** "The prediction service returned an unexpected response. Please try again.", no page errors, form usable. `j4-04` |

## Journey 5 — Responsive (PASS)

`documentElement.scrollWidth − clientWidth` measured on all 7 routes at three viewports
(21 measurements, `docs/phase_6/evidence/responsive.json`):

| Viewport | Overflow | Notes |
|---|---|---|
| 390×844 | **0 px on all 7 routes** | history/status tables scroll inside their own card (intentional, page never overflows) |
| 768×1024 | **0 px on all 7 routes** | history table still inside its scroll container |
| 1440×900 | **0 px on all 7 routes** | two-column layouts active |

Screenshots: `j5-dashboard-{mobile,tablet,desktop}.png`,
`j5-predict-{mobile,tablet,desktop}.png`.

## Defects found by these journeys (all fixed and re-verified)

1. **Blank page on contract violation** (D3) — runtime response guards + `ErrorBoundary`.
2. **`/ready` 503 discarded** (D4) — status page now explains *not ready*.
3. **Drawer ignored Escape** (D6) — keyboard close + focus into panel.
4. **Contrast failure on every page** (D5) — found by the axe pass that ran between journeys.

## Not covered (stated plainly)

- Firefox and WebKit were **not** exercised (engines cannot launch here — see
  `accessibility_report.md`); Chromium-only coverage.
- Screen-reader output (NVDA/VoiceOver) was not verified; only automated ARIA rules and keyboard
  operation.
- No network-condition matrix beyond a single deterministic 26 s timeout.
