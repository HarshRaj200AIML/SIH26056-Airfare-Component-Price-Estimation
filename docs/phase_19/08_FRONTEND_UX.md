# Phase 19 — Frontend UX

## Route

`/explain` (Step 3 of 3). It uses the prediction stored in session storage and calls
`POST /api/v1/explanations/predict` with `top_k=12`. The browser never computes SHAP.

## Layout

1. **Page header** — “Why this estimate?”, a recompute button and a description that names the
   reconciliation and the non-causal boundary.
2. **From baseline to estimate** — four summary blocks:
   - model estimate (canonical ₹3,390.58)
   - empirical interval (₹1,519.43 – ₹5,261.73)
   - baseline (₹21,047.50)
   - net feature effect (−₹17,656.92)
   The additivity block shows `baseline + displayed contributions + omitted remainder = reconstructed`
   and “✓ matches the estimate” when the response is within tolerance. Warnings, if any, are listed.
3. **In plain language** — `human.summary`, baseline sentence, up to six bullets plus the omitted
   remainder, strongest influence, interpretation and the `deterministic_template` marker.
4. **Feature contributions** — existing signed bar chart and accessible table, now labelled with the
   displayed/omitted counts.
5. **Sidebar** — method and SHAP version, exact disclaimer, “Not causal” caveat, reading guide,
   and a link back to results.
6. **Explanation assistant** — suggested questions, free-text question, loading/error/answer states,
   grounded badge, intent, facts used and limitations. Unsupported questions show “Not answerable
   from this explanation”.

The required disclaimer is rendered verbatim:

> These explanations describe how the trained model produced its estimate. They do not establish causal airline pricing decisions and do not represent live ticket prices.

## States

| State | Behavior |
|---|---|
| No prediction | Empty state “Nothing to explain yet” with a link to `/predict` |
| Loading | Skeleton grid with a screen-reader “Loading the reconciled SHAP explanation…” message |
| API error | Existing `ErrorState`; model-unavailable errors point at `best_model.joblib` instead of a retry loop |
| Outside tolerance | Red “does not reconcile within tolerance — treat this explanation as unavailable” |
| Assistant unsupported | Neutral badge, refusal text, no facts |
| Assistant error | Danger alert with the API message |

## Accessibility and responsiveness

- Charts have an `aria-label` and a numeric table equivalent.
- Async regions use `aria-busy`/`aria-live`.
- The assistant form has a label, a description and a `maxLength` of 400.
- The existing responsive Playwright checks still pass at 834×1112 and 390×844, including no
  horizontal overflow.

## Verification

- `frontend/src/pages/ExplainPage.test.tsx`: 7 tests — Phase 19 endpoint/body, values, reconciliation,
  prose, methodology, caveat, exact disclaimer, empty state, 503 error, assistant success,
  unsupported refusal and assistant error.
- `qa/e2e/explanations.spec.ts`: real predict → explain journey, canonical values, additivity,
  prose, exact disclaimer, grounded answer, unsupported refusal, refresh, empty state and batch
  reachability.
- Full browser suite: **18/18 passed**, with the auto guard failing any console error, failed request
  or 5xx.
