"""Booking-window feasibility analysis.

This is the question the whole project rests on: does ``days_left`` carry usable signal, and what
would be lost without it? Nothing here trains a model. Signal is quantified with cell-mean variance
decomposition (an ANOVA-style statistic) and rank correlation, both of which are descriptive.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def coverage(df: pd.DataFrame) -> dict[str, Any]:
    d = pd.to_numeric(df["days_left"], errors="coerce")
    return {
        "column_present": True,
        "non_null": int(d.notna().sum()),
        "non_null_pct": round(100 * d.notna().mean(), 4),
        "min": int(d.min()),
        "max": int(d.max()),
        "n_distinct_values": int(d.nunique()),
        "mean": round(float(d.mean()), 3),
        "median": float(d.median()),
        "booking_timestamp_present": "booking_timestamp" in df.columns,
        "departure_date_present": "departure_date" in df.columns,
        "derived_booking_date_possible": "departure_date" in df.columns and "days_left" in df.columns,
    }


def distribution(df: pd.DataFrame) -> pd.DataFrame:
    agg = (
        df.groupby("days_left")["price"]
        .agg(n="size", median="median", mean="mean",
             p25=lambda s: s.quantile(0.25), p75=lambda s: s.quantile(0.75))
        .reset_index().round(2)
    )
    agg["share_pct"] = (100 * agg["n"] / len(df)).round(3)
    return agg


def by_route(df: pd.DataFrame) -> pd.DataFrame:
    def ratio(sub: pd.DataFrame) -> float:
        early = sub.loc[sub["days_left"] <= 7, "price"].median()
        late = sub.loc[sub["days_left"] >= 21, "price"].median()
        return round(float(early / late), 4) if pd.notna(early) and pd.notna(late) and late else np.nan

    rows = []
    for route, sub in df.groupby("route_id"):
        rows.append({
            "route": route, "n": len(sub),
            "days_left_min": int(sub["days_left"].min()), "days_left_max": int(sub["days_left"].max()),
            "days_left_distinct": int(sub["days_left"].nunique()),
            "median_fare_le7d": round(float(sub.loc[sub["days_left"] <= 7, "price"].median()), 2)
            if (sub["days_left"] <= 7).any() else np.nan,
            "median_fare_ge21d": round(float(sub.loc[sub["days_left"] >= 21, "price"].median()), 2)
            if (sub["days_left"] >= 21).any() else np.nan,
            "short_vs_long_ratio": ratio(sub),
        })
    return pd.DataFrame(rows).sort_values("n", ascending=False).reset_index(drop=True)


def by_airline(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for air, sub in df.groupby("airline"):
        early = sub.loc[sub["days_left"] <= 7, "price"].median()
        late = sub.loc[sub["days_left"] >= 21, "price"].median()
        rows.append({
            "airline": air, "n": len(sub),
            "median_fare_le7d": round(float(early), 2) if pd.notna(early) else np.nan,
            "median_fare_ge21d": round(float(late), 2) if pd.notna(late) else np.nan,
            "short_vs_long_ratio": round(float(early / late), 4) if pd.notna(early) and pd.notna(late) and late else np.nan,
            "days_left_distinct": int(sub["days_left"].nunique()),
        })
    return pd.DataFrame(rows).sort_values("n", ascending=False).reset_index(drop=True)


def _cell_mean_r2(y: pd.Series, keys: list[str], frame: pd.DataFrame) -> float:
    """Share of variance explained by group means (descriptive, not a trained model)."""
    ss_total = float(((y - y.mean()) ** 2).sum())
    if ss_total == 0:
        return 0.0
    means = frame.groupby(keys, dropna=False)[y.name].transform("mean")
    ss_within = float(((y - means) ** 2).sum())
    return round(1 - ss_within / ss_total, 6)


def variance_decomposition(df: pd.DataFrame) -> dict[str, Any]:
    frame = df.copy()
    frame["y"] = np.log1p(frame["price"].astype(float))

    # the feature dataset carries duration_hours/duration_minutes, not the raw 'duration' column
    if "duration_hours" in frame.columns:
        dur = frame["duration_hours"]
    elif "duration_minutes" in frame.columns:
        dur = frame["duration_minutes"] / 60.0
    else:
        dur = frame["duration"]
    frame["duration_band"] = pd.cut(
        pd.to_numeric(dur, errors="coerce").astype(float),
        bins=[0, 2, 3, 5, 10, 100],
        labels=["<2h", "2-3h", "3-5h", "5-10h", ">10h"],
    ).astype(str)
    base_keys = [c for c in ["source_city", "destination_city", "class", "airline"] if c in frame.columns]
    levels = {
        "global_mean": (0.0, []),
        "route_x_cabin_x_airline": (_cell_mean_r2(frame["y"], base_keys, frame), base_keys),
        "route_x_cabin_x_airline_x_duration_band": (None, base_keys + ["duration_band"]),
        "route_x_cabin_x_airline_x_days_left": (None, base_keys + ["days_left"]),
        "route_x_cabin_x_airline_x_duration_band_x_days_left": (
            None, base_keys + ["duration_band", "days_left"]),
    }
    # (duration_band was created above)
    for name, (value, keys) in levels.items():
        levels[name] = (value if value is not None else _cell_mean_r2(frame["y"], keys, frame), keys)

    r2_no_dw = levels["route_x_cabin_x_airline_x_duration_band"][0]
    r2_with_dw = levels["route_x_cabin_x_airline_x_duration_band_x_days_left"][0]
    delta = r2_with_dw - r2_no_dw
    return {
        "target_transform": "log1p(price)",
        "levels": {k: {"r2": v[0], "keys": v[1]} for k, v in levels.items()},
        "r2_without_days_left": r2_no_dw,
        "r2_with_days_left": r2_with_dw,
        "incremental_r2_from_days_left": round(delta, 6),
        "share_of_explained_variance_from_days_left_pct": round(100 * delta / r2_with_dw, 2)
        if r2_with_dw else 0.0,
    }


def rank_correlation(df: pd.DataFrame) -> dict[str, Any]:
    overall = df[["days_left", "price"]].dropna()
    rho_all = overall["days_left"].corr(overall["price"], method="spearman")
    within = []
    for _, sub in df.groupby(["source_city", "destination_city", "class", "airline"]):
        if len(sub) >= 30 and sub["days_left"].nunique() >= 5 and sub["price"].nunique() > 1:
            r = sub["days_left"].corr(sub["price"], method="spearman")
            if pd.notna(r):
                within.append(r)
    return {
        "spearman_overall": round(float(rho_all), 4),
        "spearman_within_group_median": round(float(np.median(within)), 4) if within else None,
        "groups_evaluated": len(within),
        "groups_positive": int(sum(1 for r in within if r > 0)),
        "groups_negative": int(sum(1 for r in within if r < 0)),
    }


def ablation_feasibility(df: pd.DataFrame, decomposition: dict) -> list[dict[str, str]]:
    has_date = "departure_date" in df.columns
    return [
        {
            "variant": "A. With days_left (as published)",
            "constructible": "yes",
            "what_can_be_inferred":
                "booking-window effects are learnable; the model can price the same itinerary at "
                "different lead times, which is the SIH problem statement's core requirement",
            "what_cannot_be_inferred":
                "the mechanism (demand vs revenue-management) and any causal claim; the capture date "
                "of each observation is unknown, so 'days before departure' is trusted as published",
            "evidence": f"days_left adds {decomposition['incremental_r2_from_days_left']:.4f} R² "
                        f"({decomposition['share_of_explained_variance_from_days_left_pct']:.2f}% of "
                        f"explainable log-fare variance) over route/cabin/airline/duration cell means",
        },
        {
            "variant": "B. Without days_left (booking window dropped)",
            "constructible": "yes",
            "what_can_be_inferred":
                "route, carrier, cabin, duration and stop effects; a fare level per itinerary family",
            "what_cannot_be_inferred":
                "any 'book now vs wait' statement; the same itinerary is mis-priced across lead times, "
                "and MAE will be dominated by booking-window variation the model cannot see",
            "evidence": f"cell-mean R² falls from {decomposition['r2_with_days_left']:.4f} to "
                        f"{decomposition['r2_without_days_left']:.4f} when days_left is removed",
        },
        {
            "variant": "C. With reconstructed booking_date (departure_date - days_left)",
            "constructible": "no" if not has_date else "yes (derived)",
            "what_can_be_inferred":
                "nothing extra: the derived date is algebraically determined by two columns already "
                "present, so it adds no information and no independent observation",
            "what_cannot_be_inferred":
                "genuine capture chronology. Because this corpus has no departure_date, the derived "
                "date cannot even be computed; manufacturing one would be fabrication",
            "evidence": "not available in this corpus: 'departure_date' column absent",
        },
    ]


def analyse(df: pd.DataFrame) -> dict[str, Any]:
    decomp = variance_decomposition(df)
    return {
        "coverage": coverage(df),
        "distribution": distribution(df),
        "by_route": by_route(df),
        "by_airline": by_airline(df),
        "decomposition": decomp,
        "correlation": rank_correlation(df),
        "ablation": ablation_feasibility(df, decomp),
    }
