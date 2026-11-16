"""Assemble the ML-ready feature dataset.

Contract
--------
* the target (``price``) is never used to build an input feature;
* no frequency/target encoding happens here — those are computed on training folds in Phase 3;
* no booking timestamp is invented; ``booking_date_derived`` exists only when a travel date exists,
  and is marked DERIVED;
* the exported feature allowlist is explicit so the training phase cannot drift from this dataset.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.data_processing.cleaning import LOW_COST_CARRIERS
from src.features import flight_features, route_features, temporal_features

TARGET_COLUMN = "price"
ID_COLUMNS = ["row_id", "itinerary_group_id"]

# Inputs the model may use. Price-derived and quality-flag columns are excluded by construction.
FEATURE_ALLOWLIST = [
    # raw categorical inputs
    "airline", "flight", "source_city", "destination_city", "class",
    "departure_time", "arrival_time",
    # route
    "route", "route_id", "route_unordered", "is_metro_pair",
    # flight
    "duration_hours", "duration_minutes", "total_stops", "is_nonstop",
    "departure_slot_ordinal", "arrival_slot_ordinal",
    "departure_hour_proxy", "arrival_hour_proxy", "is_red_eye", "is_early_departure",
    "duration_per_stop",
    # booking window
    "days_left", "booking_window_category", "lead_time_group",
    # airline attributes
    "is_low_cost", "airline_route",
]

# Columns that must never appear as model inputs.
FORBIDDEN_FEATURES = [
    "price", "price_zscore", "group_median_price", "group_ratio", "iqr_lower", "iqr_upper",
    "outlier_class", "booking_date_derived", "departure_date", "booking_timestamp",
    "flag_any_issue", "flag_fare_out_of_policy", "flag_iqr_outlier", "flag_zscore_outlier",
]


def booking_window_features(days_left: pd.Series) -> pd.DataFrame:
    """Bucket the booking window. Buckets describe the same information at coarser resolution."""
    d = pd.to_numeric(days_left, errors="coerce")
    feats = pd.DataFrame(index=days_left.index)
    feats["days_left"] = d.astype("Int64")
    feats["booking_window_category"] = pd.cut(
        d, bins=[-1, 3, 7, 14, 30, 60, np.inf],
        labels=["0-3", "4-7", "8-14", "15-30", "31-60", "60+"],
    ).astype(str)
    feats["lead_time_group"] = pd.cut(
        d, bins=[-1, 7, 21, np.inf], labels=["short", "medium", "long"]
    ).astype(str)
    return feats


def itinerary_group_id(df: pd.DataFrame) -> pd.Series:
    """Stable itinerary identity: the scheduled service, independent of booking window."""
    keys = ["flight", "source_city", "destination_city", "class"]
    keys = [k for k in keys if k in df.columns]
    return df[keys].astype(str).agg("|".join, axis=1)


def build_feature_dataset(cleaned: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    feats = pd.DataFrame(index=cleaned.index)
    feats["row_id"] = cleaned["row_id"]
    feats["itinerary_group_id"] = itinerary_group_id(cleaned)

    for col in ["airline", "flight", "source_city", "destination_city", "class",
                "departure_time", "arrival_time"]:
        feats[col] = cleaned[col]

    feats = pd.concat([feats, route_features.build(cleaned)], axis=1)
    feats = pd.concat([feats, flight_features.build(cleaned)], axis=1)
    feats = pd.concat([feats, booking_window_features(cleaned["days_left"])], axis=1)

    feats["is_low_cost"] = cleaned["airline"].isin(LOW_COST_CARRIERS).astype("Int64")
    feats["airline_route"] = cleaned["airline"].astype(str) + "|" + feats["route"]

    temporal, temporal_status = temporal_features.build(cleaned)
    if temporal_status["available"]:
        feats = pd.concat([feats, temporal], axis=1)

    feats[TARGET_COLUMN] = cleaned[TARGET_COLUMN].astype(float)
    # keep quality flags in the dataset for auditing but outside the model allowlist
    for col in [c for c in cleaned.columns if c.startswith("flag_")]:
        feats[f"audit_{col}"] = cleaned[col]

    present = [c for c in FEATURE_ALLOWLIST if c in feats.columns]
    missing = [c for c in FEATURE_ALLOWLIST if c not in feats.columns]

    status = {
        "rows": int(len(feats)),
        "target_column": TARGET_COLUMN,
        "feature_allowlist": present,
        "allowlist_columns_not_available": missing,
        "forbidden_columns_present_as_features": [c for c in FORBIDDEN_FEATURES if c in present],
        "temporal": temporal_status,
        "categorical_features": [c for c in present
                                 if not pd.api.types.is_numeric_dtype(feats[c])],
        "numeric_features": [c for c in present if pd.api.types.is_numeric_dtype(feats[c])],
        "high_cardinality": {c: int(feats[c].nunique())
                             for c in ["flight", "airline_route", "route_id"] if c in feats.columns},
    }
    return feats, status


def assert_no_target_leakage(feature_df: pd.DataFrame, allowlist: list[str] | None = None) -> None:
    """Raise if the model allowlist contains the target or any documented forbidden column."""
    allowed = allowlist or FEATURE_ALLOWLIST
    bad = [c for c in allowed if c in FORBIDDEN_FEATURES]
    if bad:
        raise AssertionError(f"target-derived or forbidden columns in feature allowlist: {bad}")
    if TARGET_COLUMN in allowed:
        raise AssertionError("target column must never be a model input")
