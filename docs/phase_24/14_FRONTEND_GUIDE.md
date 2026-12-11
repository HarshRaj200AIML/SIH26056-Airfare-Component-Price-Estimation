# Phase 24 — Frontend guide (`/model-research`)

## 1. Routing and navigation

* Route: `/model-research`, lazy-loaded in `frontend/src/App.tsx` with a `PageLoader` fallback.
* Sidebar: new entry **Model research** (`FlaskConical` icon) directly after *Model evaluation*
  (`frontend/src/components/layout/Sidebar.tsx`). Navigation count in `AppShell.test.tsx` updated 16 → 17
  with an explicit href assertion.

## 2. Client bindings

`frontend/src/lib/api/endpoints.ts` adds six wrappers, all `GET`:

```ts
api.modelResearchOverview()
api.modelResearchExperiments({ stage?, family?, status?, limit, offset })
api.modelResearchComparison({ stage?, family? })
api.modelResearchSegments({ dimension, limit, offset })
api.modelResearchLeaderboard()
```

Types live in `frontend/src/lib/api/types.ts` (`ResearchOverview`, `ResearchSnapshot`,
`ResearchComparisonRow`, `ResearchSegmentRow`, `ResearchLeaderboard`, `ResearchLibraryStatus`, …). Metric
blocks are `Record<string, number | string | null>` because they are copied artifact values, not
recomputed here.

## 3. Page structure

`frontend/src/pages/ModelResearchPage.tsx`:

1. **Header** — "Model research", eyebrow "Phase 24 · Research".
2. **Experimental banner** — status, the "Phase 3 remains active" note and the active artifact's sha256
   prefix and size.
3. **Four stat cards** — frozen candidate + validation MAE, test MAE/RMSE/R², test MAE vs baseline (%),
   experiments recorded / failed, promotion = none.
4. **Frozen vs baseline table** — MAE, RMSE, R², MAPE, MdAPE, P90 error, bias on both splits, with a note
   that R² is not accuracy and MAPE is reported beside MdAPE.
5. **Comparison table** — finalists, then the frozen row, then the remaining recorded rows; validation and
   test MAE, MAPE, fit seconds, status badge. Test cells read "not evaluated" where no test value exists;
   the caption explains the single post-freeze evaluation.
6. **Segments card** — dimension selector (8 dimensions) and a table of group, n, MAE, signed bias and a
   "small sample" badge when `sufficient_sample` is false.
7. **Hyderabad–Bangalore card** — the all-cabins Phase 3 reference, the frozen candidate's value, the
   Business-only slice (labelled as a different population) and an explicit warning that the bias persists.
8. **Search protocol card** — method string, grid sizes, screening rows, finalist count, ensemble weight
   step, and per-library `AVAILABLE` / `NOT AVAILABLE` badges with the note that nothing was installed.
9. **Rank-stability table** — screening rank, screen validation MAE, finalist validation MAE, finalist flag.

Loading uses skeletons; failures use the shared `ErrorState` with retry; empty states are explicit rather
than blank.

## 4. Behavioural guarantees

* No client-side computation of metrics: every number rendered is a server field.
* A missing library is displayed as `NOT AVAILABLE`; there is no placeholder score.
* Test values are only shown where the API supplies them; nothing is inferred.
* The page never says a candidate was promoted or established.

## 5. Tests

`frontend/src/pages/ModelResearchPage.test.tsx` (5 tests, MSW-backed fixtures in
`frontend/src/tests/fixturesPhase24.ts`):

* states the research candidate is experimental and Phase 3 remains active (and "promotion: none");
* reports all four optional libraries as NOT AVAILABLE and names the deterministic grid;
* shows the frozen candidate, the baseline comparison table and the weak segment;
* describes the single post-freeze test evaluation and that R² is not an accuracy percentage;
* keeps the long experiment id breakable (it is rendered as a `break-all` line in the card body, never in the
  card description, where an unbreakable token widened the page at 390 px — see 19 §7).

Handlers for the four read paths are registered in `frontend/src/tests/server.ts`.

## 6. Verification

Final verification (doc 19) opened the page in a real Chromium browser against the live API:
`npx vitest run` — 15 files, **91 tests**, all passing; `npm run typecheck` clean; `npm run build` succeeded.
Screenshots: `artifacts/phase_24/final_verification/frontend/` (`desktop_1440_fixed.png`,
`mobile_390_fixed.png`, `error_state_api_down.png`). Both widths have zero horizontal page overflow; wide
tables scroll inside their own `overflow-x: auto` wrappers.
