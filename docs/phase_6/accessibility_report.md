# Phase 6 — Accessibility & Cross-Browser Report

Target: **WCAG 2.2 AA** as an evaluation objective. Automated coverage only — this report does not
claim WCAG conformance.

Evidence: `docs/phase_6/evidence/axe_results.json`, `docs/phase_6/evidence/accessibility_manual.json`,
`docs/phase_6/evidence/cross_browser.txt`, screenshots in `docs/phase_6/screenshots/`.

## 1. Automated audit — axe-core on every route

axe-core (tags `wcag2a, wcag2aa, wcag21a, wcag21aa, wcag22aa`) injected into the live pages at
1440×900, against the PostgreSQL-backed API.

### First run (before fixes)

| Page | Violations | Nodes affected |
|---|---|---|
| `/` | color-contrast (serious) | 9 |
| `/predict` | color-contrast (serious) | 6 |
| `/results` | color-contrast (serious) | 6 |
| `/explain` | color-contrast (serious) | 21 |
| `/history` | color-contrast (serious) | 55 |
| `/model` | color-contrast (serious) | 7 |
| `/status` | color-contrast (serious) | 5 |
| **Total** | **7 rule violations** | **109 nodes** |

Single root cause: design token `--color-ink-400: #8494a8` = **3.1:1** on white and **2.9:1** on the
canvas colour, used for ids, meta text, timestamps and captions.

**Fix:** token changed to `#5f6d84` (5.24:1 on white, 4.91:1 on canvas, 4.81:1 on `brand-50`), which
keeps the visual hierarchy while meeting 4.5:1 for normal text.

### Second run (after fix)

| Page | Violations | Passed rules | Incomplete (manual review) |
|---|---|---|---|
| `/` | **0** | 21 | 1 |
| `/predict` | **0** | 29 | 0 |
| `/results` | **0** | 25 | 1 |
| `/explain` | **0** | 26 | 1 |
| `/history` | **0** | 25 | 0 |
| `/model` | **0** | 24 | 0 |
| `/status` | **0** | 23 | 0 |

The 3 "incomplete" items are `color-contrast` checks on text rendered over gradients (the dashboard
hero and the results highlight), where axe cannot compute a background colour automatically. They were
inspected visually: the hero text is `ink-700`/`ink-900` on a `brand-50` gradient (≥ 7:1) and the
results highlight is `ink-900` on `brand-50`. Treated as **manual pass**, not as an automated pass.

## 2. Manual checks performed

| Check | Result |
|---|---|
| `lang="en"` on `<html>` | ✅ |
| One `<h1>` per route | ✅ all 7 (`Airfare estimation overview`, `Estimate an airfare`, `Prediction results`, `Why this estimate?`, `Prediction history`, `About the model`, `API & system status`) |
| Heading order (h1 → h2 → h3, no skips) | ✅ inspected per page; section titles are h2, cards use h2/h3 |
| Skip link | ✅ first Tab stop is "Skip to content", visible focus ring |
| Visible focus on every interactive element | ✅ first 8 Tab stops all `outline: solid 2px` |
| Keyboard-only form operation | ✅ selects/inputs/checkbox reachable and operable by Tab/Arrow; errors announced via `aria-invalid` + `role="alert"` |
| Drawer keyboard | ✅ Enter on a history row opens the detail panel; **Escape closes it** (fixed in this phase); focus moves into the panel |
| Modal semantics | ✅ `role="dialog"`, `aria-modal="true"`, `aria-labelledby` |
| Chart accessibility | ✅ SHAP chart exposes `role="img"` + `aria-label="Feature contributions to the estimated fare, in rupees"`; the same numbers are in a `<table>` with a `<caption>`, so the chart has a text equivalent |
| Form labels | ✅ every control has an associated `<label>`; no placeholder-only fields |
| Validation messages | ✅ field-level text + `aria-describedby`; server errors surfaced in an alert region |
| Live regions | ✅ loading states use `aria-busy` and `sr-only` status text |
| Colour not the only signal | ✅ contribution rows state "raises"/"lowers" as text and carry signed ₹ values |
| Table semantics | ✅ `<caption>`, `<th scope="col">`, sortable/paginated controls labelled |
| Page titles | ⚠️ **same `<title>` on all routes** (`Airfare Intelligence — SIH26056`). `index.html` is static and the SPA never updates it. This is a WCAG 2.4.2 weakness for multi-page perception and is recorded as an open item, not silently ignored. |

## 3. Cross-browser testing

| Engine | Status | Detail |
|---|---|---|
| **Chromium** | ✅ exercised (all journeys, axe, responsive) | via the Cloud browser panel; the locally installed Playwright Chromium **cannot launch** in this sandbox |
| **Firefox** | ❌ **BLOCKED** | `browserType.launch: Host system is missing dependencies to run browsers` |
| **WebKit** | ❌ **BLOCKED** | `Missing libraries` (same missing-sysroot cause) |

`docs/phase_6/evidence/cross_browser.txt` contains the full error text. Local launch fails because the
container lacks browser system libraries (e.g. `libatk`, `libxkbcommon`, `libsecret`, `libhyphen`,
`libGLESv2`) and has `NoNewPrivs: 1`, so no packages can be installed. Chromium coverage therefore
comes from a different Chromium build than the one under test — same engine family, not the same
binary.

Browser-engine-specific behaviour (Firefox scrollbar widths, WebKit form controls, Safari date input)
is **unverified**. No browser console errors were observed in Chromium on any route (checked on every
journey).

## 4. Responsive re-check (part of WCAG 1.4.10)

21 measurements across `/`, `/predict`, `/results`, `/explain`, `/history`, `/model`, `/status` at
390×844, 768×1024 and 1440×900: **0 px horizontal overflow everywhere**
(`docs/phase_6/evidence/responsive.json`). The history and status tables deliberately scroll inside
their own card container on small screens.

## 5. Open items

1. **Per-route document titles** (`<title>`), and focus management on route change (move focus to the
   `h1`). Recommended next.
2. Firefox/WebKit verification on a host with the required libraries:
   `npx playwright install --with-deps firefox webkit`.
3. Screen-reader smoke test (NVDA/VoiceOver) — not performed; automated ARIA checks are not a
   substitute.
4. Automated axe check in CI (the workflow currently runs tests, not axe). The harness exists in
   `qa/node_modules/axe-core` and the JSON is reproducible by the script used here.
