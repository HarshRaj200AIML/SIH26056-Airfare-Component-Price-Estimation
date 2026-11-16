"""Duplicate detection with the crucial distinction between redundancy and repeated observations.

A row that repeats the same itinerary at a *different* ``days_left`` is a valid temporal observation
and must never be treated as a duplicate. Only byte-identical records are redundant.
"""
from __future__ import annotations

from typing import Any

import pandas as pd

ITINERARY_KEYS = ["flight", "source_city", "destination_city", "class",
                  "departure_time", "arrival_time", "duration"]
OBSERVATION_KEY = ITINERARY_KEYS + ["days_left"]


def _safe(df: pd.DataFrame, cols: list[str]) -> list[str]:
    return [c for c in cols if c in df.columns]


def exact_duplicates(df: pd.DataFrame, ignore: list[str] | None = None) -> pd.DataFrame:
    """Full-row duplicates (optionally ignoring bookkeeping columns)."""
    ignore = ignore or []
    cols = [c for c in df.columns if c not in ignore]
    dup_mask = df.duplicated(subset=cols, keep=False)
    dups = df.loc[dup_mask, cols].copy()
    if dups.empty:
        return pd.DataFrame(columns=cols + ["duplicate_group_size"])
    dups["duplicate_group_size"] = dups.groupby(cols, dropna=False)["flight"].transform("size") \
        if "flight" in cols else dups.groupby(cols, dropna=False).transform("size")
    return dups.sort_values(cols).reset_index(drop=True)


def itinerary_duplicates(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (same-itinerary-different-price, same-itinerary-same-price) audits.

    * different price at the same days_left -> contradictory observation of one itinerary
    * same price at the same days_left     -> redundant row (not a new observation)
    """
    keys = _safe(df, OBSERVATION_KEY)
    it_keys = _safe(df, ITINERARY_KEYS)
    if not keys or "price" not in df.columns:
        return pd.DataFrame(), pd.DataFrame()

    grouped = df.groupby(keys, dropna=False)["price"]
    price_spread = grouped.transform("nunique")
    counts = grouped.transform("size")

    conflicting = df.loc[(price_spread > 1)].copy()
    redundant = df.loc[(counts > 1) & (price_spread == 1)].copy()

    def summarise(sub: pd.DataFrame, it_keys_: list[str]) -> pd.DataFrame:
        if sub.empty:
            return pd.DataFrame(columns=it_keys_ + ["n_rows", "n_distinct_prices", "price_min", "price_max"])
        return (
            sub.groupby(it_keys_, dropna=False)["price"]
            .agg(n_rows="size", n_distinct_prices="nunique", price_min="min", price_max="max")
            .reset_index()
            .sort_values("n_rows", ascending=False)
        )

    return summarise(conflicting, it_keys), summarise(redundant, it_keys)


def repeated_across_booking_windows(df: pd.DataFrame) -> pd.DataFrame:
    """Itineraries observed at more than one days_left value — the temporal signal we must keep."""
    it_keys = _safe(df, ITINERARY_KEYS)
    if not it_keys or "days_left" not in df.columns:
        return pd.DataFrame()
    agg = (
        df.groupby(it_keys, dropna=False)
        .agg(n_observations=("days_left", "size"),
             n_distinct_days_left=("days_left", "nunique"),
             days_left_min=("days_left", "min"),
             days_left_max=("days_left", "max"))
        .reset_index()
    )
    out = agg[agg["n_distinct_days_left"] > 1].sort_values("n_distinct_days_left", ascending=False)
    return out.reset_index(drop=True)


def route_airline_date_combinations(df: pd.DataFrame) -> pd.DataFrame:
    """Same route+airline combinations; with no date column this is the finest grouping available."""
    cols = [c for c in ["source_city", "destination_city", "airline"] if c in df.columns]
    if not cols:
        return pd.DataFrame()
    return (
        df.groupby(cols, dropna=False)
        .agg(rows=("price", "size"), distinct_prices=("price", "nunique"),
             price_median=("price", "median"))
        .reset_index()
        .sort_values("rows", ascending=False)
        .head(50)
    )


def summarise(df: pd.DataFrame, ignore: list[str] | None = None) -> dict[str, Any]:
    ignore = ignore or ["row_id"]
    exact = exact_duplicates(df, ignore)
    conflicting, redundant = itinerary_duplicates(df)
    repeated = repeated_across_booking_windows(df)
    it_keys = _safe(df, ITINERARY_KEYS)

    exact_groups = int(len(exact["duplicate_group_size"].unique())) if not exact.empty else 0
    return {
        "exact_duplicate_rows_involved": int(len(exact)),
        "exact_duplicate_groups": exact_groups,
        "exact_duplicate_pct": round(100.0 * len(exact) / len(df), 4) if len(df) else 0.0,
        "itineraries_with_conflicting_prices": int(len(conflicting)),
        "itineraries_with_redundant_identical_rows": int(len(redundant)),
        "itineraries_observed_across_multiple_booking_windows": int(len(repeated)),
        "max_distinct_days_left_for_one_itinerary": int(repeated["n_distinct_days_left"].max())
        if not repeated.empty else 0,
        "median_distinct_days_left_for_repeated_itineraries": float(repeated["n_distinct_days_left"].median())
        if not repeated.empty else 0.0,
        "itinerary_key_used": it_keys,
        "exact": exact.head(200),
        "conflicting": conflicting.head(200),
        "redundant": redundant.head(200),
        "repeated": repeated.head(200),
        "route_airline": route_airline_date_combinations(df),
    }
