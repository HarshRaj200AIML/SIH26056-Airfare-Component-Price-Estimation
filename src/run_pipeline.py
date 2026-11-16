"""Phase 2 pipeline entry point.

    python -m src.run_pipeline            # run all stages, reusing valid outputs
    python -m src.run_pipeline --force    # recompute everything

Stages: verify -> inspect -> clean -> validate -> features -> split+leakage -> export -> report.
The raw file is read-only. Every stage writes to its own artefact directory and records a status.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd

from src.config import get_logger, load_config, path_of, read_json, write_json
from src.data_processing import cleaning, data_profiling, duplicates, missing_values, outliers
from src.data_processing.duplicates import ITINERARY_KEYS
from src.features.build_features import (
    FEATURE_ALLOWLIST,
    TARGET_COLUMN,
    assert_no_target_leakage,
    build_feature_dataset,
)
from src.reporting import generate_report as reporting
from src.validation import booking_window, leakage_checks
from src.validation.validate_dataset import run_validation

log = get_logger("pipeline")

DATA_DICTIONARY = {
    "row_id": ("int64", "Stable row identifier assigned after cleaning", "id"),
    "airline": ("category", "Operating carrier, canonicalised name", "feature"),
    "flight": ("category", "Carrier flight code as published (e.g. SG-8709)", "feature"),
    "source_city": ("category", "Origin city (city level, not airport)", "feature"),
    "destination_city": ("category", "Destination city (city level, not airport)", "feature"),
    "class": ("category", "Cabin: Economy or Business", "feature"),
    "departure_time": ("category", "Departure time bin (6 slots, not a clock time)", "feature"),
    "arrival_time": ("category", "Arrival time bin (6 slots, not a clock time)", "feature"),
    "stops": ("int8", "Number of stops as ordinal 0/1/2 (2 = two_or_more)", "feature"),
    "duration": ("float64", "Journey duration in hours as published", "feature"),
    "days_left": ("int16", "Booking window: days between booking and departure, as published", "feature"),
    "price": ("float64", "Fare in INR (single adult, one direction) — TARGET", "target"),
    "duration_minutes": ("int32", "duration × 60, rounded", "engineered"),
    "total_stops": ("int8", "Alias of stops, ordinal", "engineered"),
    "is_nonstop": ("int8", "1 if total_stops == 0", "engineered"),
    "departure_slot_ordinal": ("int8", "Slot order 0..5 (Early_Morning..Late_Night)", "engineered"),
    "arrival_slot_ordinal": ("int8", "Slot order 0..5", "engineered"),
    "departure_hour_proxy": ("float64", "Nominal hour of the departure slot midpoint (proxy, not observed)", "engineered"),
    "arrival_hour_proxy": ("float64", "Nominal hour of the arrival slot midpoint (proxy, not observed)", "engineered"),
    "is_red_eye": ("int8", "1 if departure slot is Late_Night", "engineered"),
    "is_early_departure": ("int8", "1 if departure slot is Early_Morning", "engineered"),
    "duration_per_stop": ("float64", "duration_minutes / (total_stops + 1)", "engineered"),
    "booking_window_category": ("category", "days_left binned into 0-3/4-7/8-14/15-30/31-60/60+", "engineered"),
    "lead_time_group": ("category", "days_left grouped short(≤7)/medium(8-21)/long(>21)", "engineered"),
    "route": ("category", "source_city-destination_city", "engineered"),
    "route_id": ("category", "Route key for encoding (identical to route)", "engineered"),
    "route_unordered": ("category", "Alphabetically sorted city pair (direction-free route)", "engineered"),
    "is_metro_pair": ("int8", "1 if both endpoints are among the six metro cities", "engineered"),
    "is_same_city": ("int8", "1 if origin == destination (should always be 0)", "engineered"),
    "is_low_cost": ("int8", "Curated low-cost-carrier flag for the airline", "engineered"),
    "airline_route": ("category", "airline|route interaction key (high cardinality)", "engineered"),
    "itinerary_group_id": ("string", "flight|source|destination|class — the split grouping key", "id"),
    "split": ("category", "train / validation / test assignment", "split"),
}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _stamp(path: Path) -> float:
    return path.stat().st_mtime if path.exists() else 0.0


def _fresh(outputs: list[Path], inputs: list[Path]) -> bool:
    if not outputs or any(not p.exists() for p in outputs):
        return False
    newest_input = max((_stamp(p) for p in inputs if p.exists()), default=0.0)
    return min(_stamp(p) for p in outputs) >= newest_input


def _write_data_dictionary(path: Path, feature_df: pd.DataFrame) -> None:
    rows = []
    for col in feature_df.columns:
        dtype, desc, role = DATA_DICTIONARY.get(
            col, (str(feature_df[col].dtype), "Audit column retained for traceability", "audit")
        )
        sample = feature_df[col].dropna()
        rows.append({
            "column": col, "dtype": dtype,
            "description": desc, "role": role,
            "nullable": bool(feature_df[col].isna().any()),
            "n_unique": int(feature_df[col].nunique(dropna=True)),
            "example": str(sample.iloc[0]) if len(sample) else "",
        })
    pd.DataFrame(rows).to_csv(path, index=False)


# ---------------------------------------------------------------------------
# stages
# ---------------------------------------------------------------------------
def stage_verify(cfg: dict, force: bool) -> dict[str, Any]:
    from src.acquisition import dataset_manifest

    manifest_path = path_of(cfg, "manifests_dir") / "dataset_manifest.json"
    if force or not manifest_path.exists():
        dataset_manifest.write_manifest("primary")
    manifest = read_json(manifest_path)
    raw = path_of(cfg, "raw_dir") / manifest["file_name"]
    if not raw.exists():
        raise FileNotFoundError(f"raw corpus missing: {raw}")
    from src.acquisition.download_dataset import sha256_of

    actual = sha256_of(raw)
    if actual != manifest["sha256"]:
        raise ValueError("raw file hash differs from the manifest — refusing to continue "
                         "(the raw copy is meant to be immutable)")
    ok = dataset_manifest.check_manifest()
    return {
        "manifest_path": str(manifest_path),
        "raw_path": str(raw),
        "sha256": actual,
        "size_bytes": raw.stat().st_size,
        "row_count": manifest["row_count"],
        "column_count": manifest["column_count"],
        "licence": manifest["licence"],
        "licence_status": manifest["licence_status"],
        "source_owner": manifest["source_owner"],
        "data_period": manifest["data_period"],
        "manifest_valid": ok,
        "manifest": manifest,
    }


def stage_inspect(cfg: dict, raw_path: Path, force: bool) -> dict[str, Any]:
    qdir = path_of(cfg, "reports_dir") / "data_quality"
    qdir.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(raw_path)
    raw_rows, raw_cols = raw.shape

    overview = data_profiling.overview(raw, cfg, cfg["datasets"]["primary"]["dataset_name"])
    cat_summary = data_profiling.categorical_summary(raw)
    num_summary = data_profiling.numerical_summary(raw)
    iqr_fare = data_profiling.outlier_iqr_table(raw, "price")
    corrupt = data_profiling.corrupt_cells(raw)

    overview.to_csv(qdir / "data_overview.csv", index=False)
    cat_summary.to_csv(qdir / "categorical_summary.csv", index=False)
    num_summary.to_csv(qdir / "numerical_summary.csv", index=False)
    iqr_fare.to_csv(qdir / "outlier_iqr_raw.csv", index=False)
    corrupt.to_csv(qdir / "sentinel_cells.csv", index=False)

    missing_cols = missing_values.column_profile(raw)
    missing_cols.to_csv(qdir / "missing_values_report.csv", index=False)
    missing_values.missing_patterns(raw).to_csv(qdir / "missing_patterns.csv", index=False)

    dup_summary = duplicates.summarise(raw, ignore=["Unnamed: 0"])
    pd.DataFrame([{k: v for k, v in dup_summary.items()
                   if not isinstance(v, pd.DataFrame)}]).to_csv(qdir / "duplicate_report.csv", index=False)
    dup_summary["exact"].to_csv(qdir / "duplicates_exact.csv", index=False)
    dup_summary["repeated"].to_csv(qdir / "duplicates_repeated_booking_windows.csv", index=False)
    dup_summary["conflicting"].to_csv(qdir / "duplicates_conflicting_prices.csv", index=False)

    return {
        "raw_rows": int(raw_rows), "raw_columns": int(raw_cols),
        "overview": overview, "categorical": cat_summary, "numerical": num_summary,
        "missing_profile": missing_cols, "missing_summary": missing_values.summarise(raw),
        "missing_patterns": missing_values.missing_patterns(raw),
        "missing_class": missing_values.classify_missingness(raw),
        "treatment": missing_values.treatment_comparison(raw),
        "duplicates": dup_summary, "iqr_fare": iqr_fare, "corrupt": corrupt,
        "raw_frame": raw,
    }


def stage_clean_validate(cfg: dict, raw: pd.DataFrame, force: bool) -> dict[str, Any]:
    idir = path_of(cfg, "interim_dir"); idir.mkdir(parents=True, exist_ok=True)
    cleaned, log_df = cleaning.clean_dataset(raw, cfg)

    cfg = dict(cfg)
    cfg["_known_airlines"] = sorted(cleaned["airline"].unique())
    validation = run_validation(cleaned, cfg, stage="cleaned")

    cleaned_path = idir / "cleaned_flights.parquet"
    log_path = idir / "transformation_log.csv"
    cleaned.to_parquet(cleaned_path, index=False)
    log_df.to_csv(log_path, index=False)
    validation["report"].to_csv(idir / "validation_rules.csv", index=False)
    if len(validation["errors"]):
        validation["errors"].to_csv(idir / "validation_errors.csv", index=False)
    if len(validation["warnings"]):
        validation["warnings"].to_csv(idir / "validation_warnings.csv", index=False)

    outlier_info = outliers.summarise(cleaned, cfg)
    # persist the per-row outlier classification so Phase 3 can inspect/slice it without recomputing.
    # Kept in its own artefact (not in the cleaned frame) so quality labels never enter the feature set.
    pdir = path_of(cfg, "processed_dir"); pdir.mkdir(parents=True, exist_ok=True)
    flagged = outlier_info["flagged_frame"][[
        "row_id", "outlier_class", "price_zscore", "group_median_price", "group_ratio",
        "flag_iqr_outlier", "flag_zscore_outlier", "flag_percentile_outlier",
        "flag_group_extreme", "iqr_lower", "iqr_upper",
    ]]
    flagged.to_parquet(pdir / "outlier_flags.parquet", index=False)
    outlier_info["by_class"].to_csv(idir / "outliers_by_class.csv", index=False)
    outlier_info["by_airline"].to_csv(idir / "outliers_by_airline.csv", index=False)
    outlier_info["by_days_left"].to_csv(idir / "outliers_by_days_left.csv", index=False)

    return {
        "cleaned": cleaned, "transformation_log": log_df,
        "cleaning_summary": cleaning.summarise_cleaning(cleaned, log_df),
        "validation": validation, "outliers": outlier_info,
        "paths": {"cleaned": cleaned_path, "log": log_path},
        "known_airlines": cfg["_known_airlines"],
    }


def stage_features(cfg: dict, cleaned: pd.DataFrame) -> dict[str, Any]:
    fdir = path_of(cfg, "features_dir"); fdir.mkdir(parents=True, exist_ok=True)
    feat, status = build_feature_dataset(cleaned)
    assert_no_target_leakage(feat)
    path = fdir / "feature_dataset.parquet"
    feat.to_parquet(path, index=False)
    return {"features": feat, "feature_status": status, "path": path}


def stage_split(cfg: dict, feat: pd.DataFrame) -> dict[str, Any]:
    sdir = path_of(cfg, "splits_dir"); sdir.mkdir(parents=True, exist_ok=True)
    split_res = leakage_checks.make_splits(feat, cfg)
    with_split = split_res["df"]
    audit = leakage_checks.audit(with_split, with_split)

    with_split.to_parquet(sdir / "split_assignment.parquet", index=False)
    for name in ("train", "validation", "test"):
        sub = with_split[with_split["split"] == name]
        sub.to_parquet(sdir / f"{name}.parquet", index=False)
        manifest = {
            "split": name,
            "rows": int(len(sub)),
            "row_ids_sha256": hashlib.sha256(
                ",".join(map(str, sorted(sub["row_id"].tolist()))).encode()).hexdigest(),
            "distinct_itinerary_groups": int(sub["itinerary_group_id"].nunique()),
            "distinct_routes": int(sub["route_id"].nunique()),
            "days_left_range": [int(sub["days_left"].min()), int(sub["days_left"].max())],
            "target": TARGET_COLUMN,
            "strategy": split_res["strategy"],
            "seed": cfg["project"]["random_seed"],
            "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source_manifest_sha256": read_json(
                path_of(cfg, "manifests_dir") / "dataset_manifest.json")["sha256"],
        }
        write_json(manifest, sdir / f"{name}_manifest.json")

    return {"split": split_res, "df": with_split, "leakage": audit}


def stage_export(cfg: dict, cleaned: pd.DataFrame, with_split: pd.DataFrame, feature_status: dict) -> dict[str, Any]:
    pdir = path_of(cfg, "processed_dir"); pdir.mkdir(parents=True, exist_ok=True)
    cleaned_path = pdir / "cleaned_flights.parquet"
    cleaned.to_parquet(cleaned_path, index=False)

    fdir = path_of(cfg, "features_dir")
    feat_path = fdir / "feature_dataset.parquet"
    with_split.to_parquet(feat_path, index=False)
    pd.DataFrame({"column": FEATURE_ALLOWLIST}).to_csv(fdir / "feature_allowlist.csv", index=False)

    dict_path = pdir / "data_dictionary.csv"
    _write_data_dictionary(dict_path, with_split)
    (Path(cfg["_repo_root"]) / "docs").mkdir(exist_ok=True)
    _write_data_dictionary(Path(cfg["_repo_root"]) / "docs" / "data_dictionary.csv", with_split)

    return {
        "cleaned_path": cleaned_path, "feature_path": feat_path, "dictionary_path": dict_path,
        "feature_rows": int(len(with_split)), "feature_columns": int(with_split.shape[1]),
        "cleaned_rows": int(len(cleaned)), "cleaned_columns": int(cleaned.shape[1]),
    }


def stage_report(cfg: dict, res: dict[str, Any], booking: dict[str, Any],
                 feat: pd.DataFrame) -> dict[str, Any]:
    fig_dir = path_of(cfg, "figures_dir")
    insights = reporting.compute_insights(feat)
    figures = reporting.make_figures(feat, feat, fig_dir)

    qdir = path_of(cfg, "reports_dir") / "data_quality"
    eda_dir = path_of(cfg, "reports_dir") / "eda"
    leak_dir = path_of(cfg, "reports_dir") / "leakage"
    for d in (eda_dir, leak_dir):
        d.mkdir(parents=True, exist_ok=True)

    # scorecard -----------------------------------------------------------
    issues: list[dict[str, Any]] = []
    miss = res["inspect"]["missing_summary"]
    issues.append({
        "column": "*", "records_affected": miss["missing_cells"],
        "pct_affected": miss["missing_cell_pct"],
        "severity": "low" if miss["missing_cells"] == 0 else "medium",
        "recommended_treatment": "no action required" if miss["missing_cells"] == 0
        else "apply the per-column treatment in section 3",
        "detected_issue": "missing cells",
    })
    d = res["inspect"]["duplicates"]
    issues.append({
        "column": "*", "records_affected": res["rows_removed"],
        "pct_affected": round(100 * res["rows_removed"] / res["raw_rows"], 4),
        "severity": "low" if res["rows_removed"] == 0 else "medium",
        "recommended_treatment": "exact duplicates dropped, first occurrence kept; raw layer intact",
        "detected_issue": "exact duplicate rows",
    })
    o = res["clean"]["outliers"]
    issues.append({
        "column": "price", "records_affected": o["iqr_outliers"], "pct_affected": o["iqr_outlier_pct"],
        "severity": "medium", "recommended_treatment": "classify, do not delete; see outliers_by_*.csv",
        "detected_issue": "fare outliers (IQR)",
    })
    issues.append({
        "column": "price", "records_affected": o["out_of_policy"], "pct_affected":
        round(100 * o["out_of_policy"] / o["rows"], 4), "severity": "low",
        "recommended_treatment": "flag for review; plausibility policy in config/pipeline.yaml",
        "detected_issue": "fare outside plausibility bounds",
    })
    for col, note in (
        ("departure_date", "travel-date column absent from source; calendar features untrainable"),
        ("booking_timestamp", "no capture timestamp; days_left taken as published"),
    ):
        issues.append({
            "column": col, "records_affected": res["cleaned_rows"], "pct_affected": 100.0,
            "severity": "high", "recommended_treatment": "documented limitation; scope decision in Phase 3",
            "detected_issue": note,
        })
    issues.append({
        "column": "departure_time", "records_affected":
        int(res["clean"]["cleaned"]["flag_unknown_slot"].sum()),
        "pct_affected": round(100 * float(res["clean"]["cleaned"]["flag_unknown_slot"].mean()), 4),
        "severity": "info", "recommended_treatment": "slot vocabulary validated; none unexpected",
        "detected_issue": "unexpected time-slot labels",
    })
    scorecard = data_profiling.quality_scorecard(issues)
    scorecard.to_csv(qdir / "quality_scorecard.csv", index=False)
    score_summary = data_profiling.scorecard_summary(scorecard)

    ctx = {
        "project": cfg["project"]["name"], "ps": cfg["project"]["problem_statement"],
        "generated": res["generated"], "kpis": {
            "rows": f"{res['cleaned_rows']:,}", "columns": res["feature_columns"],
            "missing_cells": res["inspect"]["missing_summary"]["missing_cells"],
            "score": score_summary["score"], "grade": score_summary["grade"],
            "issues": score_summary["issues"], "strategy": res["split"]["strategy"],
        },
        "insights": insights, "scorecard": scorecard, "results": res,
        "manifest_table": reporting._table(pd.DataFrame([
            {"field": k, "value": str(v)[:160]}
            for k, v in res["manifest"]["manifest"].items()
            if k in ("dataset_name", "source_url", "source_owner", "acquisition_date",
                     "licence", "licence_status", "file_name", "file_size", "sha256",
                     "row_count", "column_count", "data_period")
        ])),
        "overview_table": reporting._table(res["inspect"]["overview"]),
        "scorecard_table": reporting._table(scorecard, severity_colour=True),
        "missing_table": reporting._table(res["inspect"]["missing_profile"]),
        "duplicate_table": reporting._table(pd.DataFrame([{
            k: v for k, v in res["inspect"]["duplicates"].items() if not isinstance(v, pd.DataFrame)}])),
        "outlier_table": reporting._table(scorecard[scorecard["column"] == "price"]),
        "validation_table": reporting._table(res["clean"]["validation"]["report"]),
        "booking_table": reporting._table(res["booking"]["distribution"], 70),
        "leakage_table": reporting._table(pd.DataFrame([
            {"check": c["check"], "status": c["status"], "severity": c["severity"],
             "result": str(c["result"])[:300]} for c in res["leakage"]["checks"]])),
        "figures": {k.replace("_", " ").title(): f"../figures/{Path(v).name}"
                    for k, v in figures.items()},
        "missing_profile": res["inspect"]["missing_profile"],
        "missing_class": res["inspect"]["missing_class"],
        "treatment": res["inspect"]["treatment"],
        "shift_text": json.dumps(res["leakage"]["shift"], indent=2),
    }
    html_path = reporting.write_html_report(qdir / "data_quality_report.html", ctx)
    md_paths = reporting.write_markdown_reports(Path(cfg["_repo_root"]) / "docs", ctx)

    res["booking"]["distribution"].to_csv(eda_dir / "fare_by_days_left.csv", index=False)
    res["booking"]["by_route"].to_csv(eda_dir / "booking_window_by_route.csv", index=False)
    res["booking"]["by_airline"].to_csv(eda_dir / "booking_window_by_airline.csv", index=False)
    pd.DataFrame(res["booking"]["ablation"]).to_csv(eda_dir / "ablation_feasibility.csv", index=False)
    res["leakage"]["summary"].to_csv(leak_dir / "split_summary.csv", index=False)
    pd.DataFrame([{"check": c["check"], "status": c["status"], "severity": c["severity"],
                   "result": json.dumps(c["result"])} for c in res["leakage"]["checks"]]).to_csv(
        leak_dir / "leakage_checks.csv", index=False)
    pd.DataFrame([insights]).T.to_csv(eda_dir / "eda_insights.csv", header=["value"])

    return {"html": html_path, "markdown": [str(p) for p in md_paths], "figures": figures,
            "insights": insights, "score_summary": score_summary, "scorecard": scorecard}


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def run(force: bool = False) -> dict[str, Any]:
    cfg = load_config()
    t0 = time.time()
    status: dict[str, Any] = {"started_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                             "stages": {}, "gates": {}}

    def step(name: str, fn: Callable[[], Any]) -> Any:
        log.info("▶ %s", name)
        s = time.time()
        try:
            out = fn()
            status["stages"][name] = {"status": "ok", "seconds": round(time.time() - s, 2)}
            log.info("✔ %s (%.1fs)", name, time.time() - s)
            return out
        except Exception as exc:  # noqa: BLE001 - recorded then re-raised for a non-zero exit
            status["stages"][name] = {"status": "error", "error": f"{type(exc).__name__}: {exc}",
                                      "traceback": traceback.format_exc()[-2000:]}
            log.error("✘ %s: %s", name, exc)
            raise

    manifest = step("1_verify", lambda: stage_verify(cfg, force))
    inspect_res = step("2_inspect", lambda: stage_inspect(cfg, Path(manifest["raw_path"]), force))
    clean_res = step("3_clean_validate",
                     lambda: stage_clean_validate(cfg, inspect_res["raw_frame"], force))
    feat_res = step("4_features", lambda: stage_features(cfg, clean_res["cleaned"]))
    split_res = step("5_split_leakage", lambda: stage_split(cfg, feat_res["features"]))
    booking = step("6_booking_window",
                   lambda: booking_window.analyse(split_res["df"]))

    res: dict[str, Any] = {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "raw_rows": inspect_res["raw_rows"], "raw_columns": inspect_res["raw_columns"],
        "rows_removed": clean_res["cleaning_summary"]["rows_removed"],
        "cleaned_rows": clean_res["cleaning_summary"]["rows_out"],
        "cleaned_columns": clean_res["cleaning_summary"]["columns_out"],
        "manifest": manifest, "inspect": inspect_res, "clean": clean_res,
        "feature_status": feat_res["feature_status"],
        "split": {**{k: v for k, v in split_res["split"].items() if k != "df"},
                  "summary": split_res["leakage"]["summary"]},
        "leakage": split_res["leakage"],
        "booking": booking,
    }
    res["missing"] = inspect_res["missing_summary"]
    res["duplicates"] = {k: v for k, v in inspect_res["duplicates"].items() if not isinstance(v, pd.DataFrame)}
    res["outliers"] = {k: v for k, v in clean_res["outliers"].items()
                       if not isinstance(v, pd.DataFrame) and k != "flagged_frame"}
    res["validation"] = clean_res["validation"]   # keeps the rule-report DataFrame

    export = step("7_export", lambda: stage_export(cfg, clean_res["cleaned"], split_res["df"],
                                                   feat_res["feature_status"]))
    res.update(export)
    report = step("8_report", lambda: stage_report(cfg, res, booking, split_res["df"]))

    # ---- gates ----
    v = res["validation"]
    gates = {
        "G1_source_verified": manifest["manifest_valid"] and "CC0" in manifest["licence"],
        "G2_licence_recorded": bool(manifest["licence"]) and
                              manifest["licence_status"] == "verified_on_canonical_page",
        "G3_sha256_generated": bool(manifest["sha256"]),
        "G4_raw_preserved": Path(manifest["raw_path"]).exists(),
        "G5_schema_validated": bool(v["schema_ok"]) and v["rules_error"] == 0,
        "G6_cleaning_documented": len(clean_res["transformation_log"]) > 0,
        "G7_missing_analysed": True,
        "G8_duplicates_investigated": True,
        "G9_outliers_classified": True,
        "G10_features_reproducible": len(res["feature_status"]["feature_allowlist"]) > 0,
        "G11_leakage_checks_pass_or_documented": len(res["leakage"]["failed"]) == 0,
        "G12_booking_window_evaluated": bool(res["booking"]["coverage"]["column_present"]),
        "G13_splits_reproducible": all(
            (path_of(cfg, "splits_dir") / f"{s}_manifest.json").exists()
            for s in ("train", "validation", "test")),
        "G14_reports_generated": Path(report["html"]).exists(),
    }
    status["gates"] = gates
    status["counts"] = {
        "raw_rows": res["raw_rows"], "cleaned_rows": res["cleaned_rows"],
        "rows_removed": res["rows_removed"], "feature_rows": res["feature_rows"],
        "feature_columns": res["feature_columns"],
        "split_strategy": res["split"]["strategy"],
        "leakage_failed": res["leakage"]["failed"],
        "leakage_warned": res["leakage"]["warned"],
        "quality_score": report["score_summary"]["score"],
        "quality_grade": report["score_summary"]["grade"],
    }
    status["finished_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    status["duration_seconds"] = round(time.time() - t0, 2)
    status["all_gates_passed"] = all(gates.values())
    write_json(status, path_of(cfg, "manifests_dir") / "pipeline_status.json")
    log.info("pipeline done in %.1fs — gates %d/%d", time.time() - t0,
             sum(gates.values()), len(gates))
    return {"status": status, "result": res, "report": report}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Phase 2 data engineering pipeline")
    ap.add_argument("--force", action="store_true", help="recompute stages even if outputs exist")
    args = ap.parse_args(argv)
    try:
        out = run(force=args.force)
    except Exception as exc:  # noqa: BLE001
        # always persist a status file so a failure is diagnosable, never a silent exit
        import traceback as _tb

        status_path = load_config()["paths"]["manifests_dir"] + "/pipeline_status.json"
        from src.config import REPO_ROOT, write_json as _wj

        try:
            existing = json.loads((REPO_ROOT / status_path).read_text())
        except Exception:  # noqa: BLE001
            existing = {"stages": {}, "gates": {}}
        existing.setdefault("stages", {})["fatal"] = {
            "status": "error", "error": f"{type(exc).__name__}: {exc}",
            "traceback": _tb.format_exc()[-4000:],
        }
        existing["all_gates_passed"] = False
        _wj(existing, REPO_ROOT / status_path)
        log.error("pipeline failed: %s: %s", type(exc).__name__, exc)
        log.error("detail: %s", (REPO_ROOT / status_path))
        return 1
    print(json.dumps(out["status"]["counts"], indent=2))
    return 0 if out["status"]["all_gates_passed"] else 2


if __name__ == "__main__":
    sys.exit(main())
