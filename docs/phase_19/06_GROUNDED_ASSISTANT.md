# Phase 19 — Grounded Explanation Assistant

## Principle

`POST /api/v1/explanations/ask` accepts the prediction inputs and a question. The server recomputes
the full explanation from the real model, then applies a fixed rule engine. The request has no field
for a contribution, baseline, fact or prior answer. A client therefore cannot inject a fact that the
assistant would repeat.

- No external AI service or network call.
- No language model, sampling or temperature.
- No answer without a matching intent.
- Same inputs + same question → same answer (verified twice per intent).

## Intents (evaluated in this order)

| Intent | Trigger words (examples) | Grounded | Behavior |
|---|---|---|---|
| `live_fare` | live, current price, today's fare, availability | yes | Refuses to claim a live/bookable fare |
| `guarantee` | guarantee, trust, reliable, accurate, sure | yes | States it is an estimate; quotes the empirical interval |
| `baseline` (exact word) | baseline | yes | Explains baseline + net effect + final estimate |
| `method` | shap, method, calculated, computed | yes | Quotes method, reconstruction and tolerance |
| `decreased` | lower, decrease, reduced, cheaper, negative | yes | Lists displayed negative contributions |
| `increased` | increase, higher, raised, raise, expensive, positive | yes | Lists displayed positive contributions |
| `strongest` | most, strongest, influence, important, biggest, main, top | yes | Names the largest absolute displayed effect |
| `why` | why, price, fare, high | yes | Baseline → net effect → largest shown increase/decrease |
| `unsupported` | anything else | **no** | Refuses, cites the supported question types, never guesses |

Because routing is ordered, “What increased my fare?” reaches `increased` before the generic `why`
rule, and “Is this a live fare?” reaches `live_fare`.

## Response fields

| Field | Meaning |
|---|---|
| `intent` | the matched rule (or `unsupported`) |
| `grounded` | true only when facts from the computed explanation are cited |
| `answer` | deterministic prose |
| `facts_used` | machine-readable facts used by the templates |
| `limitations` | fixed list of explanation limitations |
| `method` | `SHAP TreeExplainer (tree_path_dependent)` |
| `assistant` | `deterministic_grounded_rules` |
| `disclaimer` | exact required Phase 19 disclaimer |

## Verified behavior

Live checks on 2026-11-28:

- “Why this price?” → `why`, grounded, deterministic hash
  `b0b0ddda2f39fb462f95189ff9ac4d17b9bb20cdf9c53eecb048faa4b97b1617` on two calls.
- “What increased my fare?” → `increased`, grounded, stable hash
  `73e0e59708c772108d66056c7839158ce6bc052b2c73fd109e376968e25aefb9`.
- “What lowered my fare?” → `decreased`, grounded, stable hash
  `45a71892d51fd6d29202a04d2dbdedc97d1238aaf2ac3f20c65973a2e1372bb0`.
- “Will it rain tomorrow in Mumbai?” → `unsupported`, `grounded=false`, no facts.
- “Is this a live fare?” → `live_fare`, explicitly refuses a live-fare claim.

## UI behavior

`ExplanationAssistant` offers four suggested questions, a free-text form (max 400 characters), a
loading state, an error alert, and a result panel with the grounding badge, intent, answer, facts and
limitations. An unsupported answer is labelled “Not answerable from this explanation”, not hidden and
not presented as an answer.
