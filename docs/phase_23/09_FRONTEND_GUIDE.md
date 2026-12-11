# 09 — Frontend Guide

## 9.1 Where it lives

| Item | Path |
|---|---|
| Page | `frontend/src/pages/DataIntelligencePage.tsx` |
| Route | `/data-intelligence` (lazy, inside `AppShell`) |
| Navigation | `Sidebar.tsx` → **Data intelligence** (`Database` icon), after Batch prediction |
| API client | `api.dataProviders / dataQuality / dataIngestions / dataJob / dataReport / dataPreview / dataImport / dataObservations / dataFareHistory` |
| Types | `lib/api/types.ts` (Phase 23 section) |
| Tests | `src/pages/DataIntelligencePage.test.tsx` (4 tests), fixtures `src/tests/fixturesPhase23.ts`, handlers in `src/tests/server.ts` |

The optional API key is attached automatically: `/api/v1/data-intelligence` was added to the axios
interceptor's `needsApiKey` list, so a key saved under History → Access also works here.

## 9.2 Sections and states

1. **Header** — "Fare observation data" with the sentence "Nothing on this page is a live price."
2. **Live-data banner** (when `live_data_available: false`) — "Live fare data is unavailable" with the
   server's own message, plus "Imports below create **historical observations**, never live
   quotations."
3. **KPI row** — stored observations, routes covered, ingestion jobs, warnings stored (from `/quality`).
4. **Import fare observations**
   - file input (`.csv`, `.xlsx`) and provider select (`Detect from file` / `CSV file upload` /
     `XLSX workbook upload`);
   - **Validate (preview)** → counts grid (total / accepted / warning / rejected / duplicate / stored),
     mapping warnings, the finding table (row, severity, code, field, message) and the normalised row
     preview;
   - **Import accepted rows** → success alert with stored/rejected/duplicate counts and the disclaimer;
   - a `preview only — nothing stored` badge is always shown on a preview, and `catalogue checks
     unavailable` appears if the model catalogue could not be read.
5. **Historical fare observations** — origin/destination/cabin filters, table of observation time,
   route, airline, cabin, fare, provider and quality; footer states "Imported historical record · not
   a live fare" and the server disclaimer. Empty state explains that nothing is generated or
   simulated.
6. **Route-wise fare history** — origin/destination form; summary (observations, min, median, max) or,
   when currencies are mixed, an "Aggregates suppressed" alert; a monthly median table.
7. **Data source status** — one card per provider with availability dot, `FILE UPLOAD` / `DISABLED`
   badge, reason, and the *names* of any missing environment variables.
8. **Ingestion history** — newest 10 jobs: filename, status badge, accepted/warning/rejected/
   duplicate/stored counts, relative time, provider. A preview is labelled `preview` with `0 stored`.
9. **Quality checks** — the server's check catalogue with rejected/warning markers.

## 9.3 Honesty rules enforced in the UI

- The words "live" never label an imported row; the classification line is printed under every
  observation table and in the route-history note.
- A preview can never display a "stored" count above 0 (`inserted_rows` comes from the server, which
  returns 0 for a preview).
- The disabled provider card lists `FARE_PROVIDER_NAME`, `FARE_PROVIDER_API_ENDPOINT`,
  `FARE_PROVIDER_API_KEY` as *required*, never as configured.
- Mixed-currency history shows a suppression notice instead of a meaningless total.

## 9.4 Accessibility

- Tables have `<caption class="sr-only">`, `scope="col"` headers, and `aria-label`ed severity icons.
- Async results use `Alert … live` for announcements (`role="status"`).
- Every input is wrapped by `FieldShell`, which links label, hint and error by id.
- File input has an explicit `<label htmlFor>`; buttons expose disabled state while a request runs.

## 9.5 Verification

- `npx vitest run` → 86/86 in 14 files, including 4 new tests: live-unavailable messaging, preview
  counts + `preview only` badge, import confirmation, and the historical-record labelling.
- `npm run typecheck` exit 0; `npm run build` exit 0 (new page is a lazy chunk).
- Rendered in the running dev server at `http://127.0.0.1:5175/data-intelligence` against the live
  API: 6 observations, 3 routes, 2 jobs, 1 warning all displayed; browser console showed no errors and
  every data-intelligence request returned 200.
- Not exercised interactively: actually choosing a file and clicking through in the browser. That path
  is covered by the Vitest tests (jsdom + MSW) and by the real HTTP import executed against the live
  API, but no browser-driven upload was performed.
