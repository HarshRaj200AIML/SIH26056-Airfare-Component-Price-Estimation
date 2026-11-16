"""Flight-level features: duration, stops, and a time-of-day proxy from the binned slots.

The corpus bins departure/arrival into six slots rather than publishing clock times. We map each
slot to its nominal midpoint hour so a numeric time feature exists, and we keep the slot label as a
categorical too — the mapping is documented as a proxy, not an observed time.
"""
from __future__ import annotations

import pandas as pd

SLOT_MIDPOINT_HOUR = {
    "Early_Morning": 4.0,
    "Morning": 9.0,
    "Afternoon": 14.0,
    "Evening": 19.0,
    "Night": 22.0,
    "Late_Night": 2.0,
}
SLOT_ORDER = {"Early_Morning": 0, "Morning": 1, "Afternoon": 2, "Evening": 3, "Night": 4, "Late_Night": 5}


def build(df: pd.DataFrame) -> pd.DataFrame:
    feats = pd.DataFrame(index=df.index)

    feats["duration_hours"] = pd.to_numeric(df["duration"], errors="coerce")
    feats["duration_minutes"] = (feats["duration_hours"] * 60).round().astype("Int64")
    feats["total_stops"] = pd.to_numeric(df["stops"], errors="coerce").astype("Int64")
    feats["is_nonstop"] = (feats["total_stops"] == 0).astype("Int64")

    for prefix in ("departure", "arrival"):
        slot = df[f"{prefix}_time"].astype(str)
        feats[f"{prefix}_slot"] = slot
        feats[f"{prefix}_slot_ordinal"] = slot.map(SLOT_ORDER).astype("Int64")
        feats[f"{prefix}_hour_proxy"] = slot.map(SLOT_MIDPOINT_HOUR).astype(float)

    feats["is_red_eye"] = df["departure_time"].astype(str).isin(["Late_Night"]).astype("Int64")
    feats["is_early_departure"] = df["departure_time"].astype(str).isin(["Early_Morning"]).astype("Int64")
    # a long duration with zero stops is unusual and often indicates a data quirk
    feats["duration_per_stop"] = (
        feats["duration_minutes"] / (feats["total_stops"].fillna(0) + 1)
    ).round(2)
    return feats
