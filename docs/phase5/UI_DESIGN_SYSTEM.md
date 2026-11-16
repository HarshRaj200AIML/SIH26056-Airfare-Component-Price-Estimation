# Phase 5 — UI Design System

A light, professional analytics interface: white surfaces on a cool page tint, one brand blue, and
colour used for meaning rather than decoration. Tokens live in `frontend/src/index.css` under
`@theme`, so they are available as Tailwind utilities (`bg-brand-600`, `text-ink-500`, …).

---

## 1. Colour

| Token | Value | Use |
|---|---|---|
| `canvas` | `#f4f8fd` | page background |
| `surface` | `#ffffff` | cards, header, sidebar |
| `line` | `#e3ecf6` | default border / divider |
| `line-strong` | `#cfdced` | input and secondary-button borders |
| `brand-600` | `#0b62d6` | primary actions, active nav, links |
| `brand-700` | `#0a4fac` | hover, emphasis text |
| `brand-50` | `#eef6ff` | active nav fill, hint panels, chart wash |
| `brand-200` | `#b7daff` | accent borders on highlight cards |
| `ink-900` | `#0f172a` | headings, primary text |
| `ink-700` | `#334155` | body text |
| `ink-500` | `#5b6b82` | secondary text, labels |
| `ink-400` | `#8494a8` | placeholders, meta text |
| `success-600` | `#0f7b57` | fare-lowering contributions, "ok" state |
| `warn-600` | `#a15c00` | defaults applied, known weaknesses |
| `danger-600` | `#b42318` | fare-raising contributions, errors |

Contrast: body text `ink-700` on white ≈ 9.6:1; secondary `ink-500` ≈ 5.1:1; white on `brand-600`
≈ 4.9:1 — all above WCAG AA for their size. Colour is never the only signal: `+`/`−` signs, the words
"raises"/"lowers", icons and text labels always accompany it.

## 2. Typography

* **Family:** Inter variable (self-hosted), fallback `ui-sans-serif`.
* **Scale:** 10/11 px (labels, tracking-wide uppercase) · 12–13 px (meta, table cells) · 14 px (body) ·
  16 px (card titles) · 20–24 px (section headings) · 28–40 px (page title, fare headline).
* **Numerals:** `.tnum` (tabular figures) on every money, percentage and latency value so columns align.
* **Weights:** 400 body, 500 emphasis, 600 headings and buttons.
* Headings use `text-balance`; long amounts never wrap mid-currency.

## 3. Spacing, radius, elevation

* 4 px base scale; page gutters 16 px mobile / 24 px desktop; card padding 20→24 px; grid gap 16–20 px.
* Radii: `rounded-xl` (inputs, buttons, alerts), `rounded-2xl` (cards), `rounded-full` (badges, dots).
* Elevation: one shadow only — `--shadow-card` (1 px contact shadow plus a wide soft falloff). No
  stacked shadows, no glassmorphism except a single blurred header.

## 4. Layout and breakpoints

| Width | Behaviour |
|---|---|
| `< 640 px` | single column; 240 px sidebar replaced by a drawer; history renders as cards; forms single-column |
| `640–1023 px` | two-column forms; KPI grid 2×2; sidebar still a drawer |
| `1024–1279 px` | static 248 px sidebar; page grid becomes content + 340 px aside |
| `≥ 1280 px` | content capped at 1200 px and centred; 4-up KPI row |

Grid children are forced to `min-w-0` (`.card`, `PageGrid`) so wide tables scroll inside their own
container instead of widening the page — verified at 390 px on all seven routes.

## 5. Component inventory

| Component | Notes |
|---|---|
| `Button` | primary / secondary / ghost, `size="sm"`, `loading` swaps in a spinner and sets `aria-busy`, disabled while loading |
| `Card`, `CardHeader`, `CardBody`, `StatCard` | header takes icon, description, actions and a heading level |
| `Badge`, `StatusDot` | tones neutral/brand/success/warn/danger; uppercase 11 px |
| `Alert` | info/success/warn/danger with a fixed icon per tone; `live` opts into `aria-live` |
| `TextField`, `SelectField`, `FieldShell` | label, required marker, hint, error; `aria-invalid` + `aria-describedby` |
| `Skeleton`, `Spinner`, `PageLoader` | skeletons mirror the final layout; shimmer disabled under reduced motion |
| `EmptyState` | icon, title, explanation, one action |
| `ErrorState` | message, machine-readable code, HTTP status, request id, retry |
| `PageHeader`, `PageGrid` | eyebrow / title / description / actions; content + aside grid |
| `FareSummary`, `IntervalBand` | headline estimate, interval track with a point marker, bounds, coverage |
| `ContributionChart`, `ContributionTable` | Recharts horizontal bars + the same values as an accessible table |

## 6. Meaningful chart colour

In the explanation chart, **green lowers the fare and red raises it**, matching the app's semantics for
a traveller rather than the model's sign alone. Bars start at a zero reference line, so magnitudes are
comparable; the axis is formatted in thousands (`−₹11k … ₹3.5k`). The chart is `role="img"` with an
`aria-label`, and the adjacent table repeats every value, including the input that produced it.

## 7. State design

| State | Treatment |
|---|---|
| Loading | skeleton blocks in the shape of the content, plus `aria-busy`; never a spinner-only page |
| Empty | dashed-border panel with an icon, a sentence explaining *why* it is empty, and one route forward |
| Error | red-tinted card with the API's own message, code, status, request-id prefix and a retry button |
| Degraded | informational alert naming the missing dependency (history disabled, catalogs unavailable) |
| Success | data in place; no toast, no confetti |

## 8. Interaction rules

* Focus: 2 px brand outline with 2 px offset on every interactive element; the skip link appears on focus.
* Hover: background tint only (`brand-50`), never a colour that implies a different state.
* Transitions: 150 ms colour changes; no transform animations except the drawer.
* Destructive-looking reds are reserved for errors and fare-increasing values, never for primary actions.
* The interval is always described as model error, never a guarantee — the API's own `interval_note` and
  `disclaimer` are rendered verbatim.
