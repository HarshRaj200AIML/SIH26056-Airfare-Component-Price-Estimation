# Frontend — Batch Prediction / Upload Dataset

Route `/batch`, nav label **Batch prediction**, lazy-loaded (`BatchPredictionPage`).

## Screens
1. **Upload** — drag/drop or choose `.csv`/`.xlsx`, client-side extension/size pre-check, configured
   limits, template download, privacy/retention note.
2. **Preview** — parsed rows verbatim, file/sheet metadata, mapping table (required/missing/optional,
   conversions, notes), ignored fare column, file and mapping warnings, and **editable mapping
   controls** that revalidate the job through `POST /{job_id}/validate`.
3. **Validation** — counts (data, predictable, invalid, blank), an alert that invalid rows are kept
   and explained, table of problem rows with stable row/file-row numbers, codes and messages,
   “Download issues CSV”, and **Run predictions**.
4. **Progress** — an honest indeterminate wait: the request is synchronous, so no fake percentage.
   Shows the row count and the configured server time limit.
5. **Results dashboard** — 4 statistic cards, distribution histogram (real predictions only),
   search, allowlisted sort + direction, pagination, per-row status/fare/interval/notes, CSV and XLSX
   export, invalid-rows export, disclaimer and interval note, and “Upload another dataset”.

## States
Loading uses skeletons; transport/API failures use the existing `ErrorState`/`Alert` with
`code · HTTP status`; a failed upload stays on the upload screen (no job is invented). Resetting a job
calls `DELETE` best-effort, then clears local state.

## Design system reuse
`PageHeader`, `Card`/`CardHeader`/`StatCard`, `Button`, `Alert`, `Badge`, `EmptyState`, `Skeleton`,
`formatINR*`, `formatDateTime`, Tailwind tokens. No new design language, no new dependency.

## Accessibility
Semantic tables, labelled search/sort controls, status announced via `role="status"` on progress,
`aria-live` on errors, and the chart marked `role="img"` with a label. The existing responsive E2E
suite (including 390×844 navigation) passes with the new nav item.
