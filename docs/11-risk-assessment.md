# 11 — Risk Assessment

Scale: likelihood (L) and impact (I) each Low/Med/High; score = L×I in {1,3,9}. Review cadence:
every milestone gate. Owners are roles, not names.

| ID | Risk | Category | L | I | Score | Mitigation | Trigger / early warning | Owner |
|---|---|---|---|---|---|---|---|---|
| R-01 | **No usable booking-window data** (corpus lacks `days_left` or a capture timestamp) | Data | Med | High | 9 | Lock the Kaggle 300k corpus (has `days_left`); document derivation; if unavailable, formally reduce scope and declare the booking-window requirement unmet | Dataset audit in Phase 2 week 1 | Data lead |
| R-02 | **Licence/ToS problem** with scraped corpus or live API use | Legal | Med | High | 9 | Record licence text at acquisition; prefer official APIs within published terms; do not redistribute restricted raw files; publish provenance | Licence field empty in `data/PROVENANCE.md` | Project lead |
| R-03 | **Temporal generalisation failure** — model trained on 2022 performs poorly in 2026 | Modelling | High | Med | 9 | State limitation everywhere; chronological split; leave-one-month-out backtest; UI shows corpus period; avoid "live accuracy" claims | Test MAE ≫ validation MAE | ML lead |
| R-04 | **Leakage inflates metrics** (random split, target encoding, duplicate rows) | Modelling | Med | High | 9 | Group-disjoint chronological splits, fold-safe encoders, dedup, allowlist of features, leakage checklist in every experiment PR | Suspiciously low MAE (e.g. R² > 0.98) | ML lead |
| R-05 | **Scope creep** into booking/live pricing/alerts with real inventory | Delivery | High | Med | 9 | Written out-of-scope list (doc 01 §1.9); FRs frozen at Phase 1 sign-off; new ideas go to a backlog, not the sprint | Any FR added without a change note | Project lead |
| R-06 | **Data acquisition delay** blocks Phase 2 | Schedule | Med | Med | 3 | Start acquisition in week 1; fall back to the 10.7k corpus for pipeline bring-up while the primary corpus is secured | Day-3 checkpoint with no local dataset | Data lead |
| R-07 | **Metric misrepresentation** in the demo (cherry-picked best fold) | Integrity | Med | High | 9 | Publish all candidates' test metrics; pre-register the selection rule (06 §6.10); one test-set evaluation | A single number presented without n, period, or baseline | ML lead |
| R-08 | **API latency target missed** (SHAP too slow for p95) | Performance | Med | Med | 3 | Cache explainer; compute top-k only; measure before promising; drop to permutation importance or coefficient-based attribution for the fastest path | p95 > 300 ms in load test | Backend lead |
| R-09 | **Cold-start nonsense** — wildly wrong fare for an unseen route | Product | High | Med | 9 | Confidence=low, widen interval, route-group prior, explicit warning in payload and UI; refuse rather than silently extrapolate | Prediction outside 3× the route median | Backend lead |
| R-10 | **Auth/dependency outage** takes the demo down | Availability | Low | Med | 3 | Anonymous mode for public endpoints; JWKS caching; health checks | `/readyz` degraded | Backend lead |
| R-11 | **Secret leakage** (API key committed or shipped to browser) | Security | Low | High | 3 | Secret scanner in CI; server-side-only third-party calls; `.env` ignored; rotate on suspicion | Scanner hit / key visible in bundle | Backend lead |
| R-12 | **Team knowledge concentration** (one person owns the model) | Team | Med | Med | 3 | Pipeline documented and runnable from a clean clone; pair review on the training pipeline; model card written by a second person | Only one person can run training | Project lead |
| R-13 | **Deployment drift** (works locally, fails in container) | Ops | Med | Med | 3 | `docker compose up` CI job (NFR-026); pinned dependencies; build in CI, deploy the built image | CI green but deploy fails | Backend lead |
| R-14 | **DB schema churn** late in the project breaks history/alerts | Engineering | Med | Med | 3 | Alembic migrations from day 1; schema frozen at Phase 1 sign-off except additive changes | Migration rewriting history | Backend lead |
| R-15 | **Presentation risk** — judges ask "how is this better than Hopper?" | Evaluation | Med | High | 9 | Lead with transparency/reproducibility/explainability (doc 02 §2.7), ablation of booking window, published metrics and limitations; never claim superior accuracy | Demo script lacking a differentiation slide | Project lead |
| R-16 | **Accessibility/usability failure** in the estimator form | Usability | Low | Med | 3 | Inline errors, labels, keyboard pass (NFR-021/022) | Users cannot complete a search unaided | Frontend lead |
| R-17 | **Over-trust by users** (they book on a stale estimate) | Ethical | Med | High | 9 | Interval + period + "not a quote" copy on every result; refusal to show a bare number | Screenshot of the UI without disclaimer | Project lead |
| R-18 | **Compute limits** (free tier throttles training or serving) | Infra | Med | Low | 3 | Train locally/Colab; serve a small artefact; document hardware used for benchmarks | OOM or timeout during training | ML lead |

## Top five risks to actively manage

1. **R-01 / R-02** — data availability and legality. Both are Phase 2 entry gates.
2. **R-04** — leakage. It is the failure mode that makes every other claim worthless.
3. **R-03 / R-17** — staleness and over-trust. They are the same honest-communication problem.
4. **R-05** — scope creep under hackathon pressure.
5. **R-15** — the differentiation story must be built into the demo, not improvised.

## Kill criteria (documented in advance)

- If no corpus with a genuine booking-window feature is secured by the Phase 2 week-1 gate: reduce scope
  to route/airline/date estimation, publish the ablation, and state in the SIH submission that the
  booking-window requirement is partially met. **Do not** synthesise a booking timestamp to look complete.
- If no model beats the route × cabin × booking-window median baseline: ship the transparent
  aggregation baseline with its interval, and present the negative result as the finding.
