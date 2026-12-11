# Automated browser E2E report (Phase D)

Date: 2026-11-24. Runner: **Playwright 1.65.1**, Chromium headless shell 159.0.8154.6, Node v26.13.1.

## 1. What was installed, and why it was safe

The workspace declared Playwright in `qa/package.json` but had **no specs and no browser binaries**, so
Phase D could not run. Two additive, local-only steps were taken:

1. `npm ci` in `qa/` — installs exactly the locked `@playwright/test 1.65.1` + `axe-core` (4 packages,
   no lockfile change, no production dependency touched).
2. `npx playwright install chromium` — downloads Chromium headless shell into the user cache
   (`%LOCALAPPDATA%\ms-playwright`), not into the repository.

No paid service, no credential, no public exposure. Nothing was mocked: the suite runs against the real
Vite dev server (`127.0.0.1:5175`) and the real FastAPI service (`127.0.0.1:8011`, SQLite dev DB).

## 2. Files added

| File | Purpose |
| --- | --- |
| `qa/playwright.config.ts` | baseURL, single-worker serial run, list + json reporters, trace/screenshot on failure |
| `qa/e2e/fixtures.ts` | auto guard: fails a test on any console error, page crash, failed request or 5xx (Vite HMR and navigation-cancelled `ERR_ABORTED` excluded); shared trip fixture |
| `qa/e2e/journeys.spec.ts` | 11 desktop journeys across every required page |
| `qa/e2e/responsive.spec.ts` | tablet 834×1112 and mobile 390×844 layout/navigation checks |

## 3. Result

```
14 passed (51.9 s), 0 failed, 0 skipped
[desktop-chromium] 14 tests
```

Per-test evidence (from the reporter):

| # | Test | What it proves |
| --- | --- | --- |
| 1 | prediction → results → explainability | real fare estimate with ₹ band, results page, SHAP contributions, survives reload |
| 2 | incomplete prediction form | stays on `/predict`, shows a validation message, no navigation |
| 3 | history lists the new estimate | prediction persisted and rendered in the table |
| 4 | buy now vs wait | real advisor decision for a ₹6,500 quote |
| 5 | fare calendar | windows compared, `days_left · date effects not available` caption, "What this is not" panel |
| 6 | route optimizer | recommendation + ranked candidates + "Not a bookable itinerary" warning, survives reload |
| 7 | anomaly detection | real score result, "Not fraud detection", modified z-score explained |
| 8 | smart alerts full lifecycle | create → appears → pause → resume → delete, provider panel shows email inactive / no verified observation provider |
| 9 | eco intelligence | 304.85 kg CO2e-class result, `eco-2024-v1`, "Not a measured emission", route comparison |
| 10 | model info + status | metrics (₹2,613), data caveats, health/readiness cards |
| 11 | sidebar navigation + refresh | all 13 destinations reachable and survive a hard reload |
| 12 | tablet portrait | 6 key pages render with **no horizontal overflow** (document scrollWidth ≤ clientWidth) |
| 13 | mobile navigation | hamburger opens a navigation dialog, reaches Route Optimizer and Smart Alerts, closes on navigation |
| 14 | mobile forms | predict / eco / anomaly forms usable, no horizontal overflow |

Console/network guard: each test also asserts **zero console errors, zero page errors, zero failed
requests and zero 5xx responses** during its journey. This passed for all 14.

## 4. What the suite does not cover

* **Cross-browser** (Firefox/WebKit) — only Chromium binaries were installed.
* **Real email delivery** — correctly impossible (email provider inactive); the suite asserts the
  inactive provider state instead.
* **Observed-fare alerts** — impossible without a licensed observation provider.
* **Accessibility audit** — `qa/axe-scan.mjs` is referenced by `qa/package.json` but the script is not
  present in this worktree, so no axe run was made. Duplicate-ID/label checks came from the unit suite
  and the E2E's role-based selectors only.
* **Production build** — the suite exercises the dev server (as the existing preview does), not
  `vite preview` on the built bundle.

## 5. Notes for the next engineer

* Run with the API and SPA already up: `cd qa && npx playwright test`.
* The suite writes real rows to the SQLite dev DB (one prediction per journey, one alert that the test
  deletes again). It never touches the model or migrations.
* Failure artifacts land in `qa/test-results/` (traces, screenshots); they are diagnostic output, not
  evidence files, and may be regenerated at will.
