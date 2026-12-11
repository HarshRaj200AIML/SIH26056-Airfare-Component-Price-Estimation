# Phase 19 — Limitations

## Model and explanation limits

1. **Local, model-specific attribution.** SHAP explains how this RandomForestRegressor produced its
   output for one row. It is not an airline's pricing rationale and not a causal effect.
2. **No counterfactuals.** The API does not claim what would happen if a feature changed. Changing an
   input requires a new prediction and a new explanation.
3. **Correlated inputs share attribution.** Airline, cabin, route and booking window are correlated
   in the training corpus; their individual shares are arbitrary within the model.
4. **No date effects.** The corpus has no departure date or booking timestamp, so weekday, month,
   season, holiday and festival effects are not modelled.
5. **No live fares.** The estimate and its interval are not a quotation or availability check.
6. **Interval is empirical model error**, not a guaranteed fare range.
7. **Top-k is a display choice.** Features outside the displayed list are aggregated into
   `other_contributions_inr`; the additivity check includes that remainder so the reconstruction
   remains complete.
8. **The baseline is not a market fare.** It is the model output before this row's attributions.
9. **`is_metro_pair` is constant** in this corpus, so it normally has zero local effect.
10. **Derived features** (non-stop, low-cost, duration per stop, slot proxies) are computed by the
    backend and have no direct user input to edit.

## Assistant limits

11. **Fixed intents.** The assistant recognises a small set of question types. Anything else is
    refused rather than answered.
12. **No free-form reasoning.** It cannot compare two itineraries, forecast prices, inspect airline
    policy or answer questions outside the computed explanation.
13. **No external knowledge.** It does not browse, call an LLM or use live data.

## Operational limits

14. **Batch is capped** at 10 rows and 30 seconds by default. Both are configuration values and are
    reported by `/explanations/health`.
15. **SHAP is CPU-bound.** Handlers use the threadpool; a very large concurrent load is outside what
    was tested.
16. **SQLite persistence** is what this workspace exercised. PostgreSQL, Redis, Docker and Caddy are
    unavailable and were not tested.
17. **Explanation cache** may return a cached row (`explanation_cached=true`). It is labelled, not
    hidden.
18. **Pre-existing backend failure.** `test_model_info_has_no_paths_or_secrets` fails because Phase 3
    report CSVs are absent in this workspace. It is unrelated to Phase 19 and was left untouched.
19. **Dependency advisories.** `pip-audit` reports 8 upstream advisory entries in pyarrow 21.0.0,
    pytest 8.4.2 and black 25.12.0, published after the Phase 18 audit. No Phase 19 code path uses
    the affected functionality; no dependency was upgraded in this phase.

## Explicit non-claims

- No causal inference.
- No live ticket price or availability.
- No weekday/month/seasonality effect.
- No production capacity or SLA claim.
- No deployment or cloud verification.
