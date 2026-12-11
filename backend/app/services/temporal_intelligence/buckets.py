"""Booking-window buckets for Phase 26.

The recorded corpus only contains ``days_left`` between 1 and 49, so the last documented bucket
(46–60) can never contain a row above 49. The bucket list is still fixed and inclusive so a client
can render every band, and the observed range is published beside it.
"""

from __future__ import annotations

from itertools import pairwise
from typing import Any

import numpy as np

from .stats import describe

#: Inclusive (low, high) day ranges, in the order the dashboard renders them.
WINDOW_EDGES: tuple[tuple[int, int], ...] = (
    (0, 3),
    (4, 7),
    (8, 14),
    (15, 21),
    (22, 30),
    (31, 45),
    (46, 60),
)


def bucket_label(low: int, high: int) -> str:
    return f"{low}–{high} days before departure"


def bucket_rows(days_left: np.ndarray, fares: np.ndarray) -> list[dict[str, Any]]:
    """Fare summary per booking-window bucket, with the sample gap left visible."""
    rows: list[dict[str, Any]] = []
    total = int(days_left.size)
    for low, high in WINDOW_EDGES:
        mask = (days_left >= low) & (days_left <= high)
        rows.append({
            "bucket": f"{low}-{high}",
            "label": bucket_label(low, high),
            "min_days": low,
            "max_days": high,
            "share_pct": round(100 * int(mask.sum()) / total, 2) if total else 0.0,
            **describe(fares[mask]),
        })
    return rows


def adjacent_overlap(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Whether adjacent buckets' interquartile ranges overlap.

    Overlap means the descriptive difference between neighbouring windows is inside the spread of
    each window — not that fares are identical, and certainly not a causal statement.
    """
    out: list[dict[str, Any]] = []
    for left, right in pairwise(rows):
        if None in (left["p25"], left["p75"], right["p25"], right["p75"]):
            out.append({"from": left["bucket"], "to": right["bucket"], "overlap": None})
            continue
        out.append({
            "from": left["bucket"],
            "to": right["bucket"],
            "overlap": bool(left["p25"] <= right["p75"] and right["p25"] <= left["p75"]),
        })
    return out


def median_curve(days_left: np.ndarray, fares: np.ndarray) -> list[dict[str, Any]]:
    """Compact (bucket, median, p25, p75, n) points for a chart."""
    return [
        {
            "bucket": row["bucket"],
            "median": row["median"],
            "p25": row["p25"],
            "p75": row["p75"],
            "n": row["n"],
        }
        for row in bucket_rows(days_left, fares)
    ]


def observed_range(days_left: np.ndarray) -> dict[str, int | None]:
    if days_left.size == 0:
        return {"min": None, "max": None}
    return {"min": int(days_left.min()), "max": int(days_left.max())}


__all__ = [
    "WINDOW_EDGES",
    "adjacent_overlap",
    "bucket_label",
    "bucket_rows",
    "median_curve",
    "observed_range",
]
