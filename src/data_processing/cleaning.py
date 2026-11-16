"""Cleaning layer: raw -> cleaned, with an explicit transformation log for every change.

Principles
----------
* the raw file is never modified; cleaning writes a new artefact to data/interim;
* no row is dropped silently: every removal is logged with a reason and a count;
* price values are never altered — implausible values are *flagged*, not clipped;
* the transformation log is a machine-readable record (CSV + JSON) so a reviewer can replay it.
"""
from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd

TIME_SLOTS = ["Early_Morning", "Morning", "Afternoon", "Evening", "Night", "Late_Night"]

# Curated canonical names. Source spells them inconsistently (Air_India, GO_FIRST, Indigo).
AIRLINE_CANON = {
    "airasia": "AirAsia",
    "air asia": "AirAsia",
    "air_india": "Air India",
    "air india": "Air India",
    "go_first": "Go First",
    "go first": "Go First",
    "gofirst": "Go First",
    "indigo": "IndiGo",
    "spicejet": "SpiceJet",
    "vistara": "Vistara",
}
# Low-cost flag is a curated attribute of the carrier, not derived from fares.
LOW_COST_CARRIERS = {"AirAsia", "Go First", "IndiGo", "SpiceJet"}
STOP_MAP = {"zero": 0, "one": 1, "two_or_more": 2, "two or more": 2, "2": 2, "1": 1, "0": 0}

REQUIRED_RAW_COLUMNS = [
    "airline", "flight", "source_city", "departure_time", "stops",
    "arrival_time", "destination_city", "class", "duration", "days_left", "price",
]


def _snake(name: str) -> str:
    name = str(name).strip()
    name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name)
    name = re.sub(r"[^0-9a-zA-Z]+", "_", name)
    return name.strip("_").lower()


def standardize_columns(df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Lowercase snake_case column names; drop unnamed index columns exported by pandas."""
    log: list[dict[str, Any]] = []
    out = df.copy()
    for col in list(out.columns):
        new = _snake(col)
        if new.startswith("unnamed") or new == "serial_number":
            out = out.drop(columns=[col])
            log.append({"step": "standardize_columns", "column": col, "action": "dropped",
                        "reason": "row-index artefact exported by pandas; carries no information",
                        "rows_affected": len(out)})
            continue
        if new != col:
            out = out.rename(columns={col: new})
            log.append({"step": "standardize_columns", "column": col, "action": f"renamed->{new}",
                        "reason": "snake_case convention", "rows_affected": len(out)})
    return out, log


def canonicalize_categories(df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Normalise airline names, stop words, cabin and time slots to a controlled vocabulary."""
    out = df.copy()
    log: list[dict[str, Any]] = []

    if "airline" in out:
        before = out["airline"].astype(str).str.strip()
        mapped = before.str.lower().map(AIRLINE_CANON)
        unknown = sorted(set(before[mapped.isna()]))
        out["airline"] = mapped.fillna(before)
        changed = int((mapped.notna() & (mapped != before)).sum())
        log.append({"step": "canonicalize_airline", "column": "airline", "action": "normalised",
                    "reason": "inconsistent spellings across source (Air_India/GO_FIRST/Indigo)",
                    "rows_affected": changed,
                    "detail": f"unknown airline labels kept as-is: {unknown}"})

    if "class" in out:
        out["class"] = out["class"].astype(str).str.strip().str.lower().map(
            {"economy": "Economy", "business": "Business"}
        ).fillna(out["class"])
        log.append({"step": "canonicalize_class", "column": "class", "action": "normalised",
                    "reason": "consistent cabin labels", "rows_affected": len(out)})

    if "stops" in out:
        raw = out["stops"].astype(str).str.strip().str.lower()
        out["stops"] = raw.map(STOP_MAP)
        bad = int(out["stops"].isna().sum())
        log.append({"step": "parse_stops", "column": "stops", "action": "mapped to ordinal 0/1/2",
                    "reason": "categorical stop words -> numeric cardinality",
                    "rows_affected": len(out), "detail": f"unmapped={bad}"})

    for col in ("departure_time", "arrival_time"):
        if col in out:
            out[col] = out[col].astype(str).str.strip()
            unexpected = sorted(set(out[col]) - set(TIME_SLOTS))
            log.append({"step": "validate_time_slot", "column": col, "action": "checked",
                        "reason": "slot must be one of six documented bins",
                        "rows_affected": int((~out[col].isin(TIME_SLOTS)).sum()),
                        "detail": f"unexpected labels: {unexpected}"})
    return out, log


def coerce_types(df: pd.DataFrame, cfg: dict) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Coerce numeric columns and record how many values failed to parse (never silently)."""
    out = df.copy()
    log: list[dict[str, Any]] = []
    numeric = {"duration": float, "days_left": "Int64", "price": float}
    for col, dtype in numeric.items():
        if col not in out:
            continue
        before = out[col]
        coerced = pd.to_numeric(before, errors="coerce")
        failed = int(coerced.isna().sum() - before.isna().sum())
        out[col] = coerced.astype(dtype) if dtype != "Int64" else coerced.round().astype("Int64")
        log.append({"step": "coerce_numeric", "column": col, "action": f"cast->{dtype}",
                    "reason": "numeric type required for validation and features",
                    "rows_affected": failed,
                    "detail": "values that failed to parse were set to NA and flagged, not imputed"})
    return out, log


def flag_record_issues(df: pd.DataFrame, cfg: dict) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Add boolean quality flags. No values are modified and no rows removed here."""
    out = df.copy()
    c = cfg["cleaning"]
    log: list[dict[str, Any]] = []

    out["flag_fare_nonpositive"] = out["price"].isna() | (out["price"] <= 0)
    out["flag_fare_out_of_policy"] = out["price"].notna() & (
        (out["price"] < c["min_fare_inr"]) | (out["price"] > c["max_fare_inr"])
    )
    out["flag_duration_out_of_range"] = out["duration"].isna() | (
        (out["duration"] < c["min_duration_hours"]) | (out["duration"] > c["max_duration_hours"])
    )
    out["flag_same_city"] = out["source_city"].astype(str).str.lower() == out["destination_city"].astype(str).str.lower()
    out["flag_negative_days_left"] = out["days_left"].notna() & (out["days_left"] < 0)
    out["flag_unknown_stops"] = out["stops"].isna()
    out["flag_unknown_slot"] = ~out["departure_time"].isin(TIME_SLOTS) | ~out["arrival_time"].isin(TIME_SLOTS)
    out["flag_any_issue"] = out[[c for c in out.columns if c.startswith("flag_")]].any(axis=1)

    for col in [c for c in out.columns if c.startswith("flag_")]:
        n = int(out[col].sum())
        log.append({"step": "flag_records", "column": col, "action": "flagged",
                    "reason": "record-level quality signal retained for audit; no value changed",
                    "rows_affected": n})
    return out, log


def drop_exact_duplicates(df: pd.DataFrame, subset: list[str], enabled: bool) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Drop only *exact* duplicate rows, keeping the first occurrence. Logged, reversible from raw."""
    if not enabled:
        return df, [{"step": "deduplicate", "column": "*", "action": "skipped",
                     "reason": "disabled by config", "rows_affected": 0}]
    before = len(df)
    out = df.drop_duplicates(subset=subset, keep="first").reset_index(drop=True)
    removed = before - len(out)
    return out, [{"step": "deduplicate", "column": "*", "action": "drop_exact_duplicates",
                  "reason": "identical records across all source columns; no information lost",
                  "rows_affected": removed,
                  "detail": f"subset={subset}"}]


def clean_dataset(raw: pd.DataFrame, cfg: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run the full cleaning chain and return (cleaned_df, transformation_log_df)."""
    df, log = standardize_columns(raw)
    missing = [c for c in REQUIRED_RAW_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"source is missing required columns: {missing}")

    df, step = canonicalize_categories(df)
    log += step
    df, step = coerce_types(df, cfg)
    log += step
    df, step = flag_record_issues(df, cfg)
    log += step

    source_cols = [c for c in df.columns if not c.startswith("flag_")]
    df, step = drop_exact_duplicates(df, source_cols, cfg["cleaning"]["drop_exact_duplicates"])
    log += step

    df["row_id"] = np.arange(len(df), dtype=np.int64)
    df["source_dataset"] = cfg["datasets"]["primary"]["dataset_name"]
    df["currency"] = "INR"
    log.append({"step": "assign_row_id", "column": "row_id", "action": "assigned",
                "reason": "stable identifier for reproducible split manifests",
                "rows_affected": len(df)})

    log_df = pd.DataFrame(log)
    return df, log_df


def summarise_cleaning(cleaned: pd.DataFrame, log_df: pd.DataFrame) -> dict[str, Any]:
    flag_cols = [c for c in cleaned.columns if c.startswith("flag_")]
    return {
        "rows_out": int(len(cleaned)),
        "columns_out": int(cleaned.shape[1]),
        "rows_removed": int(log_df.loc[log_df["action"] == "drop_exact_duplicates", "rows_affected"].sum())
        if not log_df.empty else 0,
        "flags": {c: int(cleaned[c].sum()) for c in flag_cols},
        "records_with_any_issue": int(cleaned["flag_any_issue"].sum()),
        "transformation_steps": log_df["step"].dropna().unique().tolist() if not log_df.empty else [],
    }
