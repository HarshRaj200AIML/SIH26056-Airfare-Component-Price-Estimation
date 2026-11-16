"""Outlier detection and *classification*.

An expensive fare is not an error. This module separates:
  genuine_premium      - high price explained by cabin/business class or long duration
  extreme_but_valid    - statistically extreme yet consistent with its own route/cabin group
  suspicious           - extreme relative to its own (route, cabin, airline) group with no explanation
  out_of_policy        - outside the configured plausibility bounds; flagged for review, not deleted
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def iqr_bounds(series: pd.Series, k: float = 1.5) -> tuple[float, float]:
    q1, q3 = series.quantile([0.25, 0.75])
    iqr = q3 - q1
    return float(q1 - k * iqr), float(q3 + k * iqr)


def flag_outliers(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Add per-row outlier flags. Values are never modified."""
    out = df.copy()
    price = out["price"].astype(float)

    low, high = iqr_bounds(price)
    out["flag_iqr_outlier"] = (price < low) | (price > high)

    z = (price - price.mean()) / price.std(ddof=0)
    out["price_zscore"] = z.round(4)
    out["flag_zscore_outlier"] = z.abs() > 3.0

    p01, p99 = price.quantile([0.01, 0.99])
    out["flag_percentile_outlier"] = (price < p01) | (price > p99)

    # group-relative extremeness: how far from the median of its own route+cabin+airline group
    gcols = [c for c in ["source_city", "destination_city", "class", "airline"] if c in out.columns]
    grp = out.groupby(gcols, dropna=False)["price"]
    out["group_median_price"] = grp.transform("median")
    out["group_ratio"] = (price / out["group_median_price"]).round(4)
    out["flag_group_extreme"] = out["group_ratio"] > 3.0

    c = cfg["cleaning"]
    out["flag_out_of_policy"] = (price < c["min_fare_inr"]) | (price > c["max_fare_inr"])

    def classify(row: pd.Series) -> str:
        if row["flag_out_of_policy"]:
            return "out_of_policy"
        if not (row["flag_iqr_outlier"] or row["flag_zscore_outlier"]):
            return "normal"
        if row["class"] == "Business" and row["group_ratio"] >= 1.0:
            return "genuine_premium"
        if row["flag_group_extreme"]:
            return "suspicious"
        return "extreme_but_valid"

    out["outlier_class"] = out.apply(classify, axis=1)
    out["iqr_lower"], out["iqr_upper"] = round(low, 2), round(high, 2)
    return out


def summary_by(df: pd.DataFrame, by: str | list[str]) -> pd.DataFrame:
    """Per-group fare distribution with that group's own IQR fence."""
    keys = [by] if isinstance(by, str) else list(by)
    rows = []
    for key, sub in df.groupby(keys, dropna=False):
        price = sub["price"].astype(float)
        low, high = iqr_bounds(price)
        rows.append({
            **(dict(zip(keys, key)) if isinstance(key, tuple) else {keys[0]: key}),
            "n": len(price), "min": round(float(price.min()), 2),
            "p25": round(float(price.quantile(0.25)), 2),
            "median": round(float(price.median()), 2),
            "p75": round(float(price.quantile(0.75)), 2),
            "max": round(float(price.max()), 2),
            "iqr_lower": round(low, 2), "iqr_upper": round(high, 2),
            "n_above_fence": int((price > high).sum()),
        })
    return pd.DataFrame(rows).sort_values("n", ascending=False).reset_index(drop=True)


def summarise(df: pd.DataFrame, cfg: dict) -> dict[str, Any]:
    flagged = flag_outliers(df, cfg)
    price = flagged["price"].astype(float)
    cls_counts = flagged["outlier_class"].value_counts().to_dict()
    n = len(flagged)

    def pct(x: int) -> float:
        return round(100.0 * x / n, 4) if n else 0.0

    by_class = (
        flagged.groupby("class", dropna=False)["price"]
        .agg(n="size", median="median", p95=lambda s: s.quantile(0.95), max="max")
        .round(2).reset_index()
    )
    by_airline = (
        flagged.groupby("airline", dropna=False)["price"]
        .agg(n="size", median="median", p99=lambda s: s.quantile(0.99), max="max")
        .round(2).reset_index().sort_values("median", ascending=False)
    )
    by_days_left = (
        flagged.groupby("days_left", dropna=False)["price"]
        .agg(n="size", median="median", p95=lambda s: s.quantile(0.95)).round(2).reset_index()
    )
    return {
        "rows": n,
        "iqr_bounds": [float(flagged["iqr_lower"].iloc[0]), float(flagged["iqr_upper"].iloc[0])],
        "iqr_outliers": int(flagged["flag_iqr_outlier"].sum()),
        "iqr_outlier_pct": pct(int(flagged["flag_iqr_outlier"].sum())),
        "zscore_outliers": int(flagged["flag_zscore_outlier"].sum()),
        "zscore_outlier_pct": pct(int(flagged["flag_zscore_outlier"].sum())),
        "percentile_outliers": int(flagged["flag_percentile_outlier"].sum()),
        "group_extreme": int(flagged["flag_group_extreme"].sum()),
        "out_of_policy": int(flagged["flag_out_of_policy"].sum()),
        "price_skew": round(float(price.skew()), 4),
        "price_kurtosis": round(float(price.kurt()), 4),
        "class_counts": {str(k): int(v) for k, v in cls_counts.items()},
        "class_pct": {str(k): pct(int(v)) for k, v in cls_counts.items()},
        "price_quantiles": {q: round(float(price.quantile(q)), 2)
                            for q in (0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99, 0.999)},
        "by_class": by_class,
        "by_airline": by_airline,
        "by_days_left": by_days_left,
        "flagged_frame": flagged,
    }
