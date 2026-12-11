# Phase 3 diagnostic artefact gap — investigation

Investigated 2026-11-24, read-only. **No artefact was generated, restored or modified; no test was
changed.** Restoring or generating these files needs your approval (see §6).

## 1. The symptom

`backend/tests/test_model_loading.py::test_model_info_has_no_paths_or_secrets` fails:

```
assert any("Hyderabad" in w for w in body["known_weaknesses"])
```

`known_weaknesses` in `GET /api/v1/model-info` is built by
`backend/app/services/model_service.py::_known_weaknesses()`, which reads two optional files from
`settings.reports_dir` (default `reports/phase3/`):

| File | Columns used | Purpose |
| --- | --- | --- |
| `bias_by_cabin.csv` | `group`, `bias`, `n` | cabin-level bias findings (threshold \|bias\| ≥ ₹500) |
| `error_by_route.csv` | `group`, `mae`, `bias`, `n` | the two worst routes by test MAE — the Hyderabad–Bangalore Business disclosure |

Both files are **absent** in this worktree (`reports/phase3/` contains `diagnostics.json`,
`feature_importance_summary.json`, `shap_status.json`, `uncertainty.json` and `figures/` only), so the
list is empty and the assertion on the Hyderabad disclosure fails. The endpoint itself is correct: it
degrades to an empty optional list, by design (`except (OSError, KeyError, ValueError)` → warning log).

## 2. Provenance of the missing files

They are produced by the Phase 3 evaluation script
`src/evaluation/analyze.py`:

* line 97: `t.to_csv(rep_dir / f"error_by_{name}.csv", index=False)` — with `name == "route"` gives
  `error_by_route.csv`;
* line 108: `bias.to_csv(rep_dir / "bias_by_cabin.csv", index=False)`
* the same run also writes `diagnostics.json`, `worst_predictions.csv`, `cv_scores.csv`,
  `model_comparison.csv` and the `figures/*.png` set.

`reports/phase3/diagnostics.json` still contains the cabin block:

```json
[{"group": "Business", "n": 13426, "bias": 956.84, "median_actual": 52287.0, "median_predicted": 53754.67},
 {"group": "Economy",  "n": 31607, "bias": 17.83,  "median_actual": 5372.0,  "median_predicted": 5655.69}]
```

so the cabin CSV's numbers survive in JSON form. **Route-level error rows do not survive** — the JSON has
no `error_by_route` key (keys: `bias_by_cabin`, `error_share_top1pct`, figure paths, `median_abs_error`,
`selected`, `share_within_10pct`, `share_within_20pct`, `test_metrics`).

The figure paths recorded inside `diagnostics.json` are
`/workspace/chats/48c703b46fb31f49f94f0502/reports/phase3/figures/...`, i.e. the artefacts were produced
in a different environment and only the JSON/figures were carried into this worktree. The CSVs were not.

## 3. Can the script simply be re-run here?

Not as it stands, and not safely:

1. `analyze.py` loads the Phase 3 feature table (`data/phase3/...`) and needs a `split == "test"` column.
   `data/phase3/` in this worktree contains only `tuning/`; the audited feature table is not present.
2. It also reads `reports/phase3/model_comparison.csv` (line 120) to draw the comparison figure — that
   file is missing too.
3. It writes into the **same** `reports/phase3/` directory: `diagnostics.json`, `worst_predictions.csv`,
   `cv_scores.csv`, `model_comparison.csv` and every `figures/*.png`. Re-running it would overwrite
   historical QA evidence — which the Phase 12–16 rules forbid.

Conclusion: the files cannot be regenerated from the artefacts present in this worktree, and the only
generator script would overwrite historical evidence if it could run.

## 4. What this does and does not invalidate

* It does **not** affect the model, its metrics, any Phase 12–16 endpoint, or any other Phase 3–11 test:
  `GET /model-info` still reports `phase3-v1.0.0`, MAE ₹2,613.2787, R² 0.953121, n = 300,153,
  conformal half-widths, and the data limitations.
* It **does** mean the two-machine-readable disclosures (cabin bias, worst-route error) are normally
  empty in this worktree, and the Hyderabad–Bangalore Business weakness is then only visible in the
  narrative documentation (`docs/phase3/MODEL_CARD.md`, `docs/phase_10/model_limitations.md`), not in
  the API payload.

## 5. Options (none executed)

| Option | What it needs | Risk |
| --- | --- | --- |
| A. Restore from the original Phase 3 run output | The two CSV files from the environment that produced `diagnostics.json` | None to code; provenance must be recorded. Best option for fidelity. |
| B. Reconstruct `bias_by_cabin.csv` **only** from `diagnostics.json` | Nothing external; values already recorded (`Business`, `Economy` rows) | Faithful to the recorded numbers, but a *derived* file, not the original artefact; would need a clear provenance note. |
| C. Regenerate with `src/evaluation/analyze.py` | The Phase 2/3 audited feature table + `model_comparison.csv`; and a change of output directory to avoid overwriting | Highest effort, and the script currently writes over historical evidence — needs a sandboxed output path first. |
| D. Leave as-is | Nothing | One pre-existing test keeps failing; disclosure stays narrative-only. |

`error_by_route.csv` (the file the failing assertion actually needs) can only come from option A or C —
its numbers are not stored anywhere in this worktree.

## 6. Decision — **Option D approved** (2026-11-24)

The project owner approved **Option D**: accept the missing Phase 3 CSV artefacts as a documented
limitation for now.

What that means, and what stays fixed in place:

* **No CSV was fabricated, reconstructed or regenerated.** `reports/phase3/` still contains only
  `diagnostics.json`, `feature_importance_summary.json`, `shap_status.json`, `uncertainty.json` and
  `figures/`. No provenance-annotated substitute was written.
* **No test was modified, skipped or weakened.** The suite is reported exactly as it runs:
  244 passed, 10 skipped, **1 failed** (`test_model_loading.py::test_model_info_has_no_paths_or_secrets`).
  Full backend success is explicitly **not** claimed.
* **No model, database or historical QA evidence was touched.** `models/phase3/best_model.joblib` still
  hashes to `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4`.
* **The API behaviour is correct, not degraded:** `GET /api/v1/model-info` returns 200 with
  `phase3-v1.0.0`, MAE ₹2,613.2787, R² 0.953121, n = 300,153 and the conformal intervals. Only the
  optional `known_weaknesses` list is empty in this worktree, so the two machine-readable disclosures
  (cabin bias, worst-route error) are absent from the payload while the Hyderabad–Bangalore Business
  weakness remains documented narratively (`docs/phase3/MODEL_CARD.md`,
  `docs/phase_10/model_limitations.md`).

### How to close it later (if ever revisited)

1. **Preferred:** copy the original `bias_by_cabin.csv` and `error_by_route.csv` from the environment
   that produced `reports/phase3/diagnostics.json` into `reports/phase3/` (columns:
   `group,bias,n` and `group,mae,bias,n`), then run
   `PYTHONPATH=. .venv/Scripts/python.exe -m pytest backend/tests/test_model_loading.py -q`
   and expect 1 failure to disappear without any code change.
2. **Alternative:** reconstruct the Phase 3 evaluation inputs (the audited feature table with a `split`
   column plus `reports/phase3/model_comparison.csv`), run `src/evaluation/analyze.py` with its output
   redirected to a scratch directory — never over `reports/phase3/` — verify the produced CSVs against
   `diagnostics.json` (§2 values above), then copy only the two CSVs in.
3. Re-run the full backend suite and update this document plus `FINAL_PHASE_12_16_REPORT.md`; do not
   edit the failing test under any circumstances.

Historical options considered (for the record): **A** supply the original CSV pair; **B** reconstruct
`bias_by_cabin.csv` from `diagnostics.json` only (the route file's numbers exist nowhere in this
worktree); **C** sandboxed regeneration with `analyze.py`; **D** (chosen) accept and document.
