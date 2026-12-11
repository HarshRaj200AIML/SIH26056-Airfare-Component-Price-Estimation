# Phase 25 — Limitations and Blockers

## Status vocabulary

- **COMPLETE** — implemented and verified with recorded evidence.
- **COMPLETE WITH LIMITATIONS** — implemented, verified, with the limits below.
- **NOT VERIFIED** — could not be exercised on this machine.
- **BLOCKED** — prevented by an explicit project rule or a missing external dependency.

## Limitations

1. **Business under-coverage is real.** At 80 % nominal, Business coverage is 78.39 %. It is
   reported as measured and not adjusted. Widening the Business width would raise coverage at the
   cost of interval width; that trade-off was not made because it changes the served Phase 3
   interval.
2. **Exchangeability assumption.** Conformal coverage assumes calibration (validation) and
   evaluation (test) rows are exchangeable. The dataset has no booking timestamp, so there is no
   temporal guarantee and no seasonality claim.
3. **Single fixed dataset.** All reliability numbers describe the recorded 2022 corpus. They are
   not live market statistics and will not track future fares.
4. **Route coverage is uneven.** 30 directional routes; 4 are weak. Per-route conformal widths
   are measured for routes with ≥ 500 test rows but are **not served** — the cabin width is
   served, and on weak routes that width under-covers (e.g. 32.76 % on Hyderabad→Bangalore).
5. **Hyderabad→Bangalore Business remains weak.** Measured MAE ₹15,057.34, bias +₹14,906.73,
   98.0 % over-predicted. Phase 25 discloses it; it does not fix it. No promotion or correction
   was made.
6. **Sample thresholds are operational, not statistical.** 30 / 100 / 500 are documented rules of
   thumb. They reduce the chance of presenting noise as evidence; they do not make a 30-row
   segment reliable.
7. **Quantile-convention difference.** Phase 25 widths differ from the Phase 3 artifact by
   ₹0.06 (Economy) and ₹1.24 (Business) because of the finite-sample quantile convention. The
   Phase 3 file is still the served one.
8. **Documentation inconsistency in older Phase 3 notes.** Some notes quote Business ₹5,232.00;
   the artifact and served intervals use ₹9,971.65. Phase 25 reports the artifact value. The old
   note is flagged, not rewritten.
9. **No player/route OOD for unseen airlines in the UI form.** The prediction form only offers
   trained categories, so `unseen airline` can only be exercised through the API. The OOD path is
   unit-tested and API-verified; the form cannot produce it.
10. **Confidence is a category, not a probability.** No numeric reliability score is produced,
    because no calibration study supports such an interpretation.

## Not verified on this machine

- **Playwright / E2E** — no configuration, script or spec exists in the repository. Reported
  NOT AVAILABLE. Browser verification was done manually through the preview tools instead.
- **PostgreSQL integration tests** — 14 tests skipped (`TEST_POSTGRES_URL` unset). Installing
  PostgreSQL is prohibited by the phase rules.
- **Accessibility audit tooling** — no axe/Lighthouse run; accessibility was assessed by using
  semantic tables, labelled controls and text (not colour-only) categories.

## Blocked by design (not failures)

- **Route-specific specialist model** — not trained. Hyderabad→Bangalore has 4,901 training rows,
  below the documented 5,000-row threshold. Avoided deliberately and recorded in
  `route_model_research.json`.
- **Promotion of any Phase 24/25 candidate** — prohibited by the phase rules and by the code
  (no serving path loads `models/phase25/`).
- **Deployment, cloud resources, database servers, Redis, Docker, paid services** — all
  prohibited; none were created.
- **Git operations** — all prohibited; none were executed.

## Residual risk

The weakest realistic failure mode is a user reading a `HIGH` category as "this fare is right".
The UI, API field names (`confidence_is_probability: false`), explanation text and docs all state
otherwise; the category means "the historical evidence for this slice looks adequate". That
wording is the mitigation, and it is repeated wherever the category is displayed.
