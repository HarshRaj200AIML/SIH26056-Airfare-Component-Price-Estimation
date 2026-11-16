"""Generate the five Phase 2 notebooks as valid nbformat 4.5 JSON.

Run: ./.venv/bin/python notebooks/_build_notebooks.py

The notebooks are thin, reproducible wrappers around the pipeline modules: they load the artefacts
that `python -m src.run_pipeline` produced and display them. Nothing is hard-coded, so re-running a
notebook after a pipeline run always reflects the current data.
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def md(text: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": text.splitlines(keepends=True)}


def code(text: str) -> dict:
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [],
            "source": text.splitlines(keepends=True)}


def notebook(cells: list[dict], title: str) -> dict:
    return {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.12"},
            "title": title,
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


SETUP = """import json, sys
from pathlib import Path
import pandas as pd
pd.set_option("display.width", 160, "display.max_columns", 60)

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT))
print("repo root:", ROOT)
"""

NB01 = notebook([
    md("# 01 — Dataset Inspection\n\n"
       "Structural inspection of the immutable raw corpus: dimensions, dtypes, cardinality, and the "
       "gap between what the publisher documents and what the file actually contains.\n\n"
       "Requires: `python -m src.run_pipeline` (or at least the acquisition stage)."),
    code(SETUP),
    code("""manifest = json.loads((ROOT / "data/manifests/dataset_manifest.json").read_text())
{k: manifest[k] for k in ("dataset_name", "source_owner", "licence", "sha256",
                          "file_size", "row_count", "column_count",
                          "row_count_reported_by_publisher",
                          "row_count_difference_vs_publisher", "data_period")}"""),
    code("""raw = pd.read_csv(ROOT / "data/raw" / manifest["file_name"])
print("shape:", raw.shape)
raw.dtypes.to_frame("dtype").assign(unique=raw.nunique(), sample=raw.iloc[0]).head(20)"""),
    code("""# what the publisher documents vs what is actually present
documented = ["airline", "flight", "source_city", "departure_time", "stops",
              "arrival_time", "destination_city", "class", "duration", "days_left", "price"]
print("documented columns present:", [c for c in documented if c in raw.columns])
print("extra columns:", [c for c in raw.columns if c not in documented])
print("ABSENT by design:", [c for c in ("departure_date", "booking_timestamp", "source_airport")
                             if c not in raw.columns])"""),
    code("""# categorical cardinality — the encoding problem in one table
for col in raw.select_dtypes(exclude="number").columns:
    vc = raw[col].value_counts()
    print(f"{col:18s} n_unique={vc.size:5d}  top={vc.index[0]!r} ({vc.iloc[0]:,})")"""),
    md("**Reading note.** The file carries 12 columns: the 11 documented features plus a pandas "
       "row-index artefact (`Unnamed: 0`). Row count is 108 lower than the publisher's stated "
       "300,261; the difference is recorded in the manifest rather than reconciled by guesswork."),
], "01 Dataset Inspection")

NB02 = notebook([
    md("# 02 — Data Quality Audit\n\nMissingness, duplicates, outliers and the validation rule report, "
       "read from the artefacts the pipeline wrote."),
    code(SETUP),
    code("""overview = pd.read_csv(ROOT / "reports/data_quality/data_overview.csv")
overview.T"""),
    code("""missing = pd.read_csv(ROOT / "reports/data_quality/missing_values_report.csv")
print("total missing cells:", int(missing["missing"].sum()))
missing[["column", "dtype", "missing", "missing_pct", "unique_non_null"]].head(15)"""),
    code("""patterns = pd.read_csv(ROOT / "reports/data_quality/missing_patterns.csv")
patterns.head(10)"""),
    code("""dup = pd.read_csv(ROOT / "reports/data_quality/duplicate_report.csv").T
dup.columns = ["value"]
dup"""),
    code("""repeated = pd.read_csv(ROOT / "reports/data_quality/duplicates_repeated_booking_windows.csv")
print("itineraries observed at >1 booking window:", len(repeated))
repeated.head(10)"""),
    code("""scorecard = pd.read_csv(ROOT / "reports/data_quality/quality_scorecard.csv")
scorecard"""),
    md("**Decision recorded:** no row was deleted; `outlier_class` distinguishes genuine premium "
       "fares from suspicious ones, and duplicates are dropped only when byte-identical."),
], "02 Data Quality Audit")

NB03 = notebook([
    md("# 03 — Advanced EDA\n\nFare distribution, cabin/airline/route effects, duration, stops and the "
       "booking-window curve. Figures are written to `reports/figures/`."),
    code(SETUP),
    code("""feat = pd.read_parquet(ROOT / "data/features/feature_dataset.parquet")
print("feature shape:", feat.shape)
feat[["price", "days_left", "duration_minutes", "total_stops", "class"]].describe(include="all").T"""),
    code("""from src.reporting import generate_report as rep
insights = rep.compute_insights(feat)
pd.Series(insights, name="value")"""),
    code("""from IPython.display import Image, display
for name in ["a_fare_distribution", "c_fare_by_airline", "d_days_left_vs_fare",
             "f_duration_vs_fare", "h_correlation_heatmap"]:
    p = ROOT / "reports/figures" / f"{name}.png"
    if p.exists():
        print(name); display(Image(filename=str(p)))"""),
    code("""# booking window curve — the problem statement's core signal
by_dl = pd.read_csv(ROOT / "reports/eda/fare_by_days_left.csv")
by_dl.head(20)"""),
    code("""feat.groupby("class")["price"].agg(["size", "median", "mean"]).round(2)"""),
    md("**Limitation.** No travel date exists, so weekday/seasonal analysis is impossible; "
       "that section of the EDA brief is marked NOT SUPPORTED rather than filled with invented data."),
], "03 Advanced EDA")

NB04 = notebook([
    md("# 04 — Feature Engineering\n\nHow the exported feature dataset is assembled, what is excluded, "
       "and why no encoding happens at this stage."),
    code(SETUP),
    code("""feat = pd.read_parquet(ROOT / "data/features/feature_dataset.parquet")
allow = pd.read_csv(ROOT / "data/features/feature_allowlist.csv")["column"].tolist()
print("dataset columns:", feat.shape[1], "| model allowlist:", len(allow))
feat[allow].head()"""),
    code("""# engineered columns and their dtypes
feat[allow].dtypes.to_frame("dtype").assign(n_unique=feat[allow].nunique())"""),
    code("""# booking-window bucketing is information-preserving at coarser resolution
feat.groupby("booking_window_category").agg(n=("price", "size"), median_fare=("price", "median"))"""),
    code("""# temporal features are skipped because no date column exists (no fabrication)
status = json.loads((ROOT / "data/manifests/pipeline_status.json").read_text())
print("split strategy:", status["counts"]["split_strategy"])"""),
    code("""# target must never be an input
from src.features.build_features import FORBIDDEN_FEATURES, TARGET_COLUMN
print("target in allowlist:", TARGET_COLUMN in allow)
print("forbidden in allowlist:", [c for c in allow if c in FORBIDDEN_FEATURES])"""),
    md("**Not done here on purpose:** no target/frequency encoding, no scaling. Those are fitted "
       "inside CV folds in Phase 3 so validation/test information cannot leak into them."),
], "04 Feature Engineering")

NB05 = notebook([
    md("# 05 — Leakage Analysis\n\nWhat the split can and cannot support, and the checks that guard it."),
    code(SETUP),
    code("""checks = pd.read_csv(ROOT / "reports/leakage/leakage_checks.csv")
checks[["check", "status", "severity"]]"""),
    code("""splits = pd.read_csv(ROOT / "reports/leakage/split_summary.csv")
splits"""),
    code("""from src.validation import leakage_checks
from src.config import load_config
feat = pd.read_parquet(ROOT / "data/features/feature_dataset.parquet")
cfg = load_config()
print(json.dumps(leakage_checks.protocol_feasibility(feat, cfg), indent=2))"""),
    code("""# group disjointness, verified directly from the persisted assignment
assign = pd.read_parquet(ROOT / "data/splits/split_assignment.parquet")
g = {s: set(sub["itinerary_group_id"]) for s, sub in assign.groupby("split")}
print("group overlaps:",
      len(g["train"] & g["validation"]), len(g["train"] & g["test"]), len(g["validation"] & g["test"]))"""),
    code("""# split manifests carry a row-id hash so Phase 3 can reproduce the exact partitions
for name in ("train", "validation", "test"):
    m = json.loads((ROOT / f"data/splits/{name}_manifest.json").read_text())
    print(f"{name:10s} rows={m['rows']:>7,}  row_ids_sha256={m['row_ids_sha256'][:16]}…")"""),
    md("**Verdict.** All critical checks pass. The one unresolved item is temporal: with no travel "
       "date there is no chronology to enforce, so no forward-in-time claim may be made from this "
       "evaluation. That limitation is carried into Phase 3 explicitly."),
], "05 Leakage Analysis")

FILES = {
    "01_dataset_inspection.ipynb": NB01,
    "02_data_quality_audit.ipynb": NB02,
    "03_advanced_eda.ipynb": NB03,
    "04_feature_engineering.ipynb": NB04,
    "05_leakage_analysis.ipynb": NB05,
}

if __name__ == "__main__":
    for name, nb in FILES.items():
        path = HERE / name
        path.write_text(json.dumps(nb, indent=1), encoding="utf-8")
        print("wrote", path.name)
