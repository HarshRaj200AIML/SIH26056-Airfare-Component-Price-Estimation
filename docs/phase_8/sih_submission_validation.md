# Stage 14 — SIH Final Submission Validation

**Result: PASS for accuracy.** Every number in the Phase 7 submission material was checked against the
running application, the model reports and the database. Two claims needed correction (below); nothing
invented was found.

## 1. Claim audit

| Claim in the Phase 7 material | Verified against | Verdict |
|---|---|---|
| Model = Random Forest, `phase3-v1.0.0` | live `GET /api/v1/model-info` | ✅ |
| Dataset 300,153 rows × 20 features, 6 airlines, 30 routes, `days_left` 1–49 | live `/model-info` | ✅ |
| Test MAE ₹2,613.28, R² 0.9531, MDAPE 11.77 %, p90 ₹7,186.82, bias +₹297.78 | `reports/phase3/*` (Phase 3) | ✅ unchanged, not retrained |
| Interval 80 % nominal / 81.92 % empirical, split conformal, Mondrian by cabin | live `/predict` (`interval_nominal_coverage`, `interval_empirical_coverage_pct`) | ✅ |
| Economy example ₹3,390.58 [₹1,519.43, ₹5,261.73] | live `/predict` (Delhi→Mumbai, IndiGo, 2.17 h, 15 days) | ✅ reproduced exactly |
| Business example ₹32,143.45 | live `/predict` (Mumbai→Delhi, Vistara, 2.1 h, 7 days) | ✅ reproduced exactly |
| "12 contributions" with exact additivity | live `/predict/explain` | ❌ **corrected** — default `top_k=8` returns 8 rows; the reconciliation was missing a remainder (see §2) |
| History protected by an API key | live `GET /api/v1/predictions` | ✅ 401 without, 200 with |
| 114 backend / 69 regression / 42 frontend tests | re-run today | ❌ **updated** — backend is now **118** (4 new tests since Phase 7) |
| "Historical estimates, not live fares"; no date/booking timestamp; no future-date accuracy | `methodology`, `caveat`, `interval_note` strings returned by the API | ✅ stated in the product itself |
| Hyderabad–Bangalore Business is a weak case; Business intervals wide (₹9,971.65 half-width, 78.39 %) | Phase 3/6 reports | ✅ kept visible |
| No users, revenue, adoption, partnerships or live-fare integration claimed | full-text scan of `docs/phase_7/*.md` for users/revenue/partnership/adoption/live fare/guarantee | ✅ only negations and hypotheticals ("no live fare feed", "would not guarantee") |

## 2. Corrections applied (and why they matter for the demo)

1. **Explanation truncation.** The API returns the top `top_k = 8` features, while the methodology text
   claimed `baseline + sum(contributions) = estimate`. For the Business example that left a **₹978.56**
   gap, so anyone adding up the visible rows (a judge, or the demo script) would see a mismatch. Fixed
   by returning `other_contributions_inr` (+ `contributions_omitted`) and by stating it in the
   methodology string. Live verification now reads:

   `21,047.50 (baseline) + 12,074.51 (8 shown) − 978.56 (12 omitted) = 32,143.45` — exact.
2. **Test count** updated from 114 to 118 (the API-key guard tests, the additivity test).

The Phase 7 demo script's expected numbers for `/predict` are unchanged and still reproduce.

## 3. Submission evidence index

| Item | Where | Status |
|---|---|---|
| Public staging URL | — | ⛔ none (deployment blocked) |
| Architecture diagram | `docs/phase_7/deployment_architecture.md`, `docs/phase_8/cloud_provider_evaluation.md` §3 | ✅ |
| Model metrics | `docs/phase_7/final_technical_documentation.md` §5, `reports/phase3/` | ✅ |
| Dataset summary | `docs/phase_7/final_technical_documentation.md` §3 | ✅ |
| API documentation | `/openapi.json` on the running service; `docs/phase_7/final_technical_documentation.md` §7 | ✅ |
| Live prediction screenshot | `docs/phase_7/screenshots/smoke-03-results.png`, `smoke-07-business-result.png` | ✅ (local runtime, labelled as such) |
| SHAP screenshot | `smoke-04-explain.png` | ✅ (same caveat) |
| History screenshot | `smoke-05-history.png` | ✅ |
| Deployment architecture / stack | `docs/phase_8/docker_host_verification.md`, `deploy/` | ✅ |
| Security & QA evidence | `docs/phase_7/*`, `docs/phase_8/secrets_configuration_report.md`, 118 + 69 + 42 tests | ✅ |
| Known limitations | `docs/phase_7/final_technical_documentation.md` §12, `docs/phase_8/phase_8_final_report.md` §6 | ✅ |
| Demo recording checklist | `docs/phase_7/sih_demo_script.md` | ✅ |

## 4. Presentation-specific guidance after this phase

- **Do not** show a public URL in the deck. Say the application runs in production mode and the hosted
  rollout is gated on infrastructure approval — that is accurate and still credible.
- When explaining SHAP, show the reconciliation line including the remainder; it is stronger evidence
  than claiming exact additivity from a truncated list.
- Screenshots must be captioned as "production-mode build, local host" if presented as deployment
  evidence; the moment a public URL exists, retake all nine from that origin.
- Keep the honest framing: fare **estimation** from historical patterns, ±₹7,187 p90 error, no live
  inventory, no guarantee.
