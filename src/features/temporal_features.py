"""Calendar features, built only when a travel-date column actually exists.

The primary corpus publishes no per-row travel date. At inference time the travel date *is* known
(the user selects it), but a model cannot be *trained* on calendar effects the training data never
recorded. This module therefore returns an explicit `available: False` state instead of inventing
dates — no fabricated timestamps, ever.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

DATE_COLUMN_CANDIDATES = ["departure_date", "date_of_journey", "flight_date", "travel_date"]


def parse_dates(series: pd.Series) -> pd.Series:
    """Parse dates ISO-first, falling back to day-first only when ISO parsing largely fails.

    ``dayfirst=True`` alone misreads ISO strings ("2022-03-01" -> 3 January), so the fallback is
    conditional rather than global.
    """
    iso = pd.to_datetime(series, errors="coerce", format="mixed", dayfirst=False)
    if iso.notna().mean() >= 0.95:
        return iso
    alt = pd.to_datetime(series, errors="coerce", format="mixed", dayfirst=True)
    return alt if alt.notna().sum() > iso.notna().sum() else iso


def detect_date_column(df: pd.DataFrame) -> str | None:
    for col in DATE_COLUMN_CANDIDATES:
        if col in df.columns:
            parsed = parse_dates(df[col])
            if parsed.notna().mean() > 0.95:
                return col
    return None


def build(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Return (features_df, status). features_df is empty when no date column is usable."""
    col = detect_date_column(df)
    if col is None:
        return pd.DataFrame(index=df.index), {
            "available": False,
            "reason": "no usable travel-date column in the source corpus",
            "columns_absent": DATE_COLUMN_CANDIDATES,
            "features_skipped": ["departure_day", "departure_month", "departure_year",
                                 "departure_weekday", "departure_weekend", "departure_quarter",
                                 "departure_day_of_year", "month_sin", "month_cos",
                                 "weekday_sin", "weekday_cos"],
            "implication": "calendar features are untrainable on this corpus; they remain valid "
                           "inference-time inputs for Phase 3 and need a dated corpus to be learned",
        }

    dt = parse_dates(df[col])
    feats = pd.DataFrame(index=df.index)
    feats["departure_day"] = dt.dt.day
    feats["departure_month"] = dt.dt.month
    feats["departure_year"] = dt.dt.year
    feats["departure_weekday"] = dt.dt.day_of_week
    feats["departure_weekend"] = dt.dt.day_of_week.isin([5, 6]).astype("Int64")
    feats["departure_quarter"] = dt.dt.quarter
    feats["departure_day_of_year"] = dt.dt.day_of_year
    feats["month_sin"] = np.sin(2 * np.pi * feats["departure_month"] / 12)
    feats["month_cos"] = np.cos(2 * np.pi * feats["departure_month"] / 12)
    feats["weekday_sin"] = np.sin(2 * np.pi * feats["departure_weekday"] / 7)
    feats["weekday_cos"] = np.cos(2 * np.pi * feats["departure_weekday"] / 7)
    status = {
        "available": True,
        "date_column": col,
        "parsed_ok_pct": round(100.0 * dt.notna().mean(), 4),
        "date_min": str(dt.min().date()) if dt.notna().any() else None,
        "date_max": str(dt.max().date()) if dt.notna().any() else None,
        "features_created": list(feats.columns),
    }
    return feats, status
