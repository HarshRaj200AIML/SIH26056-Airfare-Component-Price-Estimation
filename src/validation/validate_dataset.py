"""Business-rule validation producing an error log, a warning log and a rule-by-rule report.

Severity policy
---------------
ERROR   - the dataset cannot be used unless resolved (missing required column, unusable target).
WARNING - a real data issue that does not block Phase 3 (implausible fare, unknown carrier, gap).
INFO    - observation recorded for the audit trail.
"""
from __future__ import annotations

from typing import Any, Callable

import pandas as pd

from src.validation.schema import (
    REQUIRED_SOURCE_COLUMNS,
    TIME_SLOTS,
    cleaned_schema,
    feature_schema,
    validate_with_schema,
)


def _rule_missing_columns(df: pd.DataFrame) -> tuple[str, str, str, pd.DataFrame]:
    missing = [c for c in REQUIRED_SOURCE_COLUMNS if c not in df.columns]
    rows = pd.DataFrame({"column": missing}) if missing else pd.DataFrame()
    return (
        "VR-001", "required_columns_exist", "ERROR" if missing else "PASS",
        rows.assign(issue="required column absent", count=0),
    )


def _rule_target_positive(df: pd.DataFrame) -> tuple[str, str, str, pd.DataFrame]:
    bad = df[df["price"].isna() | (df["price"] <= 0)] if "price" in df else pd.DataFrame()
    return ("VR-002", "fare_must_be_positive", "ERROR" if len(bad) else "PASS",
            bad[["row_id", "price"]] if "row_id" in bad else bad)


def _rule_route_distinct(df: pd.DataFrame) -> tuple[str, str, str, pd.DataFrame]:
    if not {"source_city", "destination_city"} <= set(df.columns):
        return ("VR-003", "source_differs_from_destination", "SKIP", pd.DataFrame())
    bad = df[df["source_city"].astype(str).str.lower() == df["destination_city"].astype(str).str.lower()]
    return ("VR-003", "source_differs_from_destination", "WARNING" if len(bad) else "PASS",
            bad[["row_id", "source_city", "destination_city"]] if len(bad) else pd.DataFrame())


def _rule_days_left(df: pd.DataFrame) -> tuple[str, str, str, pd.DataFrame]:
    if "days_left" not in df:
        return ("VR-004", "days_left_non_negative", "SKIP", pd.DataFrame())
    bad = df[df["days_left"].isna() | (df["days_left"] < 0)]
    return ("VR-004", "days_left_non_negative", "ERROR" if len(bad) else "PASS",
            bad[["row_id", "days_left"]] if len(bad) else pd.DataFrame())


def _rule_duration(df: pd.DataFrame) -> tuple[str, str, str, pd.DataFrame]:
    bad = df[df["duration"].isna() | (df["duration"] <= 0)] if "duration" in df else pd.DataFrame()
    return ("VR-005", "duration_positive_and_parsed", "ERROR" if len(bad) else "PASS",
            bad[["row_id", "duration"]] if len(bad) else pd.DataFrame())


def _rule_slots(df: pd.DataFrame) -> tuple[str, str, str, pd.DataFrame]:
    cols = [c for c in ("departure_time", "arrival_time") if c in df.columns]
    if not cols:
        return ("VR-006", "time_slots_in_vocabulary", "SKIP", pd.DataFrame())
    mask = pd.Series(False, index=df.index)
    for c in cols:
        mask |= ~df[c].isin(TIME_SLOTS)
    return ("VR-006", "time_slots_in_vocabulary", "WARNING" if mask.any() else "PASS",
            df.loc[mask, ["row_id"] + cols] if mask.any() else pd.DataFrame())


def _rule_cabin(df: pd.DataFrame) -> tuple[str, str, str, pd.DataFrame]:
    bad = df[~df["class"].isin(["Economy", "Business"])] if "class" in df else pd.DataFrame()
    return ("VR-007", "cabin_in_controlled_vocabulary", "WARNING" if len(bad) else "PASS",
            bad[["row_id", "class"]] if len(bad) else pd.DataFrame())


def _rule_airline(df: pd.DataFrame, known: set[str]) -> tuple[str, str, str, pd.DataFrame]:
    if "airline" not in df or not known:
        return ("VR-008", "airline_is_recognised", "SKIP", pd.DataFrame())
    bad = df[~df["airline"].isin(known)]
    return ("VR-008", "airline_is_recognised", "WARNING" if len(bad) else "PASS",
            bad[["row_id", "airline"]] if len(bad) else pd.DataFrame())


def _rule_fare_range(df: pd.DataFrame, cfg: dict) -> tuple[str, str, str, pd.DataFrame]:
    c = cfg["cleaning"]
    bad = df[(df["price"] < c["min_fare_inr"]) | (df["price"] > c["max_fare_inr"])]
    return ("VR-009", "fare_within_plausibility_bounds", "WARNING" if len(bad) else "PASS",
            bad[["row_id", "price"]] if len(bad) else pd.DataFrame())


def _rule_row_id_unique(df: pd.DataFrame) -> tuple[str, str, str, pd.DataFrame]:
    if "row_id" not in df:
        return ("VR-010", "row_id_unique", "SKIP", pd.DataFrame())
    dups = df[df.duplicated("row_id", keep=False)]
    return ("VR-010", "row_id_unique", "ERROR" if len(dups) else "PASS", dups[["row_id"]])


def run_validation(df: pd.DataFrame, cfg: dict, stage: str = "cleaned") -> dict[str, Any]:
    """Execute every rule; return logs plus a machine-readable rule report."""
    known_airlines = set(cfg.get("_known_airlines", []))
    rules: list[Callable[[], tuple[str, str, str, pd.DataFrame]]] = [
        lambda: _rule_missing_columns(df),
        lambda: _rule_target_positive(df),
        lambda: _rule_route_distinct(df),
        lambda: _rule_days_left(df),
        lambda: _rule_duration(df),
        lambda: _rule_slots(df),
        lambda: _rule_cabin(df),
        lambda: _rule_airline(df, known_airlines),
        lambda: _rule_fare_range(df, cfg),
        lambda: _rule_row_id_unique(df),
    ]
    report, errors, warnings = [], [], []
    for rule in rules:
        rid, name, status, frame = rule()
        n = int(len(frame)) if isinstance(frame, pd.DataFrame) else 0
        report.append({"rule_id": rid, "rule": name, "status": status, "rows_affected": n})
        if status in ("ERROR", "WARNING") and isinstance(frame, pd.DataFrame) and len(frame):
            frame = frame.copy()
            frame["rule_id"] = rid
            frame["severity"] = status
            (errors if status == "ERROR" else warnings).append(frame)

    schema = cleaned_schema if stage == "cleaned" else feature_schema
    schema_ok, schema_msgs = validate_with_schema(df, schema)

    report_df = pd.DataFrame(report)
    return {
        "stage": stage,
        "rules_passed": int((report_df["status"] == "PASS").sum()),
        "rules_warning": int((report_df["status"] == "WARNING").sum()),
        "rules_error": int((report_df["status"] == "ERROR").sum()),
        "rules_skipped": int((report_df["status"] == "SKIP").sum()),
        "schema_ok": schema_ok,
        "schema_messages": schema_msgs,
        "report": report_df,
        "errors": pd.concat(errors, ignore_index=True) if errors else pd.DataFrame(),
        "warnings": pd.concat(warnings, ignore_index=True) if warnings else pd.DataFrame(),
    }
