# Phase 25.1 — Remaining Limitations

These are properties of the evidence, not defects introduced by the audit. None of them can be
fixed without changing the active model, the corpus or the evaluation protocol — all prohibited.

## Measurement limitations

1. **Business under-coverage at 80 % (78.39 %).** Measured, reported, not corrected. Caused mainly
   by a validation→test residual level shift (median absolute residual ₹3,770.29 → ₹4,398.36) and
   strong route heterogeneity. Widening the width would be tuning on the evaluation split.
2. **Exchangeability assumption.** Split conformal coverage holds under exchangeability. The corpus
   has no booking timestamp, so there is no temporal guarantee and no seasonality claim.
3. **Route heterogeneity is large.** Business coverage across routes ranges from 7.76 %
   (Hyderabad→Bangalore) to 100 % (Hyderabad→Delhi, n = 96). A single cabin width cannot serve all
   routes; per-route widths are measured but not served.
4. **Hyderabad→Bangalore Business remains weak.** MAE ₹15,057.34, bias +₹14,906.73, 98.0 %
   over-predicted, 7.76 % coverage. Disclosed everywhere; no correction, no promise of improvement.
5. **Mean-width fields use two definitions.** Phase 3 reports emitted-bound widths (lower bound
   clamped at ₹1); the Phase 25 study reports `2 × half_width`. Compare nominal widths, as
   [06_METRIC_PROVENANCE.md](06_METRIC_PROVENANCE.md) states.
6. **Frozen 2022 corpus.** Every reliability number describes the recorded dataset; nothing tracks
   live fares.

## Design limitations

7. **HIGH categories on weak routes are disclosed, not downgraded.** Four Economy slices with
   genuinely low error sit on weak routes. Forcing them to MODERATE/LOW would contradict their
   measured MAE. The route-level warning is the chosen remedy, and it is now present in the API
   (`route_context`) and the UI.
8. **`INSUFFICIENT_ROUTE_EVIDENCE` is unreachable with this corpus** (every route has ≥ 30 test
   rows). The branch remains for thinner datasets and is unit-tested; it cannot be exercised
   end-to-end here.
9. **`UNSUPPORTED_INPUT` is enforced upstream.** Schema-invalid payloads are rejected with 422
   before an assessment runs, so the reliability service never emits that outcome through the API.
10. **Sample thresholds are operational.** 30 / 100 / 500 are documented rules of thumb, not
    statistical guarantees.
11. **No numeric confidence score.** Deliberate: no calibration study supports interpreting such a
    score as a probability of correctness.

## Environment limitations

12. **Playwright is not available** — no config, script or spec in the repository. E2E reported as
    unavailable.
13. **PostgreSQL integration tests are skipped** (14 tests, `TEST_POSTGRES_URL` unset; installing a
    database server is prohibited).
14. **No SAST/DAST scanner** — security reviewed manually only.
15. **Stale ₹5,232 Business figure in older Phase 3 narrative notes.** It is absent from every
    artifact and code path; the authoritative value is ₹9,971.65. The old notes are historical and
    were not rewritten; Phase 25 and 25.1 documents flag the discrepancy.

## Not changed by design

- Phase 3 model, conformal artifact, hash and preprocessing.
- Phase 25 evidence artifacts, thresholds and decision constants.
- Experimental specialist model status (`experimental_not_active`).
- Prediction contract apart from additive fields (`reliability`, and inside it `source` and
  `route_context`).
