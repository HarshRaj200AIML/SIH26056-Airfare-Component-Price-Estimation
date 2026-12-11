# Phase 25.1 — Final Handover

## 1. Final status

**PASS**, with the limitations in [09_REMAINING_LIMITATIONS.md](09_REMAINING_LIMITATIONS.md).
Phase 25 is unchanged in its evidence and improved in two places where the API/UI contradicted
itself or omitted context. Phase 26 was not started.

## 2. Original model hash

`da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4`, 8,153,468 bytes,
`phase3-v1.0.0`; canonical fare ₹3,390.58; served interval ₹1,519.43 – ₹5,261.73. Phase 3 is the only
active prediction model.

## 3. Hyderabad–Bangalore sample-count reconciliation

- 1,450 = the **test split, all cabins** on the directional route Hyderabad→Bangalore (Phase 3's
  published figure).
- 979 = the **same test split, Business cabin only** — a strict subset.
- 1,450 − 979 = 471 Economy rows. Train: 4,901 (1,275 Business); validation: 1,503 (436 Business).
- MAE ₹10,503.19 / bias +₹10,170.18 belong to the 1,450-row population; MAE ₹15,057.34 / bias
  +₹14,906.73 / 97.96 % over-prediction / 7.76 % coverage belong to the 979-row population. No
  metric mixes populations.

## 4. Business calibration reconciliation

- ₹5,232.00: stale Phase 3 narrative figure; appears in no artifact or code path.
- ₹9,971.65: `models/phase3/conformal.json`, authoritative and **served**.
- ₹9,970.41: Phase 25 re-derivation, audit value on the dashboard.
- Both use validation residuals (13,792 Business rows) and are measured on the same 13,426 test rows;
  the ₹1.24 difference is the finite-sample quantile convention. Economy: ₹1,871.15 served vs
  ₹1,871.09 study (₹0.06).

## 5. Business coverage findings

Business coverage at 80 % is 78.39 % (Economy 83.42 %, corpus 81.92 %). The main driver is a
validation→test residual level shift (median absolute residual ₹3,770.29 → ₹4,398.36, +16.7 %);
trimming the top 1 % of residuals only recovers to 79.18 %, so outliers are secondary. Route
heterogeneity is the largest structural factor (7.76 % → 100 % across the 30 Business route slices).
Sample size is not a cause. Nothing was tuned on test.

## 6. Reliability decision findings

- Rules reproduce every label in the case matrix (strong route, HB Business, rare pair, unseen city,
  unsupported airline, unusual duration, unusual days_left, missing calibration).
- Hyderabad→Bangalore **Business is LOW in the service, the API and the UI**; the weak segment never
  receives HIGH.
- Four Economy slices on weak routes are HIGH because their own MAE is genuinely low (₹626 – ₹2,383);
  they were not forced down. Instead, every assessment now carries `route_context`, and the panel
  prints a route-level warning when the parent route is weak.
- `confidence_is_probability: false` everywhere; no percentage confidence exists.

## 7. Files changed in 25.1

**Backend**
- `backend/app/services/reliability_service.py` — served bounds reported verbatim (`source`),
  `route_context` added to assessments.
- `backend/app/services/prediction_service.py` — passes the served interval into the assessment.
- `backend/app/schemas/reliability.py` — `PredictionIntervalBlock.source`,
  `ReliabilityAssessment.route_context`.
- `backend/tests/test_phase25_1_audit.py` — new, 11 tests.
- `backend/tests/test_phase25_reliability_api.py` — prediction test now asserts bounds equality with
  the served interval (strengthened).
- `backend/scripts/phase25_1/audit_phase25_1.py` — new audit script (writes only to
  `artifacts/phase_25_1/`).

**Frontend**
- `src/lib/api/types.ts` — `source`, `route_context`.
- `src/components/results/ReliabilityPanel.tsx` — weak-route disclosure.
- `src/components/results/ReliabilityPanel.test.tsx` — new disclosure test.
- `src/tests/fixturesPhase25.ts` — fixture fields.

**Documentation**
- `docs/phase_25/11_BACKEND_API.md` — corrected benchmark interval (₹1,519.43 – ₹5,261.73) and
  interval example.
- `docs/phase_25/03_SEGMENT_METRICS.md` — corrected a garbled sentence.
- `docs/phase_25/05_UNCERTAINTY_ENGINE.md`, `06_CONFORMAL_CALIBRATION.md` — served vs audit width
  distinction.
- `docs/phase_25_1/00…10` — this audit; `artifacts/phase_25_1/` — its evidence.

**Untouched:** `models/phase3/**`, `models/phase25/**` artifacts, Phase 24 artifacts, database,
Phase 1–24 code beyond the three additive service/schema edits above.

## 8. Backend and frontend test results

- Phase 25/25.1 focused: **56 passed**.
- Full backend: **526 passed, 14 skipped** (PostgreSQL).
- Frontend: **105 passed / 17 files**.
- Typecheck: clean. Build: ✓ 743 ms. Ruff: clean.
- Browser: dashboard and prediction panel verified at 1440 and 390; console clean.
- Playwright: **not available** in the repository.

## 9. Remaining limitations

Business under-coverage (78.39 %), exchangeability without a temporal axis, route heterogeneity,
Hyderabad→Bangalore Business still weak, mean-width definitions differ, HIGH-on-weak-route is
disclosed rather than relabelled, `INSUFFICIENT_ROUTE_EVIDENCE` unreachable with this corpus,
`UNSUPPORTED_INPUT` enforced upstream, Playwright and PostgreSQL unavailable, no SAST, stale ₹5,232
note. Full text in [09_REMAINING_LIMITATIONS.md](09_REMAINING_LIMITATIONS.md).

## 10. Phase 26

Not started. No Phase 26 code, artifact, route, model or document exists.

## 11. Governance

No Git command was executed, including read-only ones. No deployment, cloud resource, hosting,
domain, certificate, paid infrastructure, database server, Redis or Docker installation was
performed. No model was retrained, replaced or promoted. Every correction is covered by a regression
test and every number above is reproducible with:

```bash
PYTHONPATH=. PYTHONIOENCODING=utf-8 ./.venv/Scripts/python.exe backend/scripts/phase25_1/audit_phase25_1.py
```
