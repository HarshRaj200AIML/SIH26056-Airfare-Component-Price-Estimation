"""Single definition of the Phase 3 model inputs, target and exclusions.

Both training and inference import this module, so the feature contract cannot drift between the two.
"""
from __future__ import annotations

from typing import Any

TARGET = "price"

NUMERIC_FEATURES = [
    "days_left",
    "duration_minutes",
    "total_stops",
    "is_nonstop",
    "departure_hour_proxy",
    "arrival_hour_proxy",
    "departure_slot_ordinal",
    "arrival_slot_ordinal",
    "is_red_eye",
    "is_early_departure",
    "is_low_cost",
    "duration_per_stop",
    "is_metro_pair",
]

CATEGORICAL_FEATURES = [
    "airline",
    "class",
    "source_city",
    "destination_city",
    "route_id",
    "departure_slot",
    "arrival_slot",
]

MODEL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES

GROUP_KEY = "itinerary_group_id"
SPLIT_COLUMN = "split"

EXCLUDED = {
    "flight": "1,561-value identifier and the split grouping key; would memorise services",
    "route": "identical to route_id",
    "route_unordered": "deterministic function of route_id",
    "duration_hours": "duration_minutes / 60",
    "booking_window_category": "binned days_left (redundant)",
    "lead_time_group": "coarser binning of days_left (redundant)",
    "is_same_city": "constant 0",
    "itinerary_group_id": "grouping key used by CV/splits",
    "row_id": "bookkeeping",
    "split": "bookkeeping",
}

# Documented as redundant-with-days_left but retained in the audit for reproducibility.
REDUNDANT = ["route", "route_unordered", "duration_hours", "booking_window_category",
             "lead_time_group", "is_nonstop", "departure_slot_ordinal", "arrival_slot_ordinal",
             "duration_per_stop", "is_metro_pair"]

# Any column computed from the target. Must never appear in MODEL_FEATURES.
FORBIDDEN = ["price", "price_zscore", "group_median_price", "group_ratio", "outlier_class",
             "iqr_lower", "iqr_upper", "flag_iqr_outlier", "flag_zscore_outlier",
             "flag_group_outlier", "flag_percentile_outlier", "flag_group_extreme"]


def audit_features(df_columns: list[str]) -> dict[str, Any]:
    """Report which expected features are present, and refuse any forbidden column."""
    missing = [c for c in MODEL_FEATURES if c not in df_columns]
    present_forbidden = [c for c in MODEL_FEATURES if c in FORBIDDEN]
    if present_forbidden:
        raise AssertionError(f"forbidden (target-derived) columns in the model features: {present_forbidden}")
    if missing:
        raise AssertionError(f"feature dataset is missing expected columns: {missing}")
    return {
        "n_features": len(MODEL_FEATURES),
        "numeric": len(NUMERIC_FEATURES),
        "categorical": len(CATEGORICAL_FEATURES),
        "missing": missing,
        "excluded_documented": EXCLUDED,
    }


def reference_values(df) -> dict[str, list]:
    """Observed category levels, used to document the schema and validate inputs."""
    return {c: sorted(df[c].dropna().astype(str).unique().tolist()) for c in CATEGORICAL_FEATURES}
