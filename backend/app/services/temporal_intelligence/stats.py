"""Descriptive fare statistics for Phase 26.

Pure functions over recorded observations. Nothing here estimates, extrapolates or fills a missing
value: an empty sample returns ``None`` fields with ``n = 0`` rather than a plausible-looking number.

Robustness policy (documented in ``docs/phase_26/03_HISTORICAL_TREND_INTELLIGENCE.md``):

* outliers are **reported, never removed** — the IQR rule counts rows outside
  ``[p25 - 1.5·IQR, p75 + 1.5·IQR]`` and both the full and the trimmed (1st–99th percentile)
  summaries are published side by side;
* the standard deviation is the sample standard deviation (``ddof = 1``);
* counts below the Phase 25 minimum (30) are flagged ``insufficient``.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import numpy as np

#: Phase 25 sample threshold, reused so the two phases never disagree about "enough evidence".
MIN_OBSERVATIONS = 30
OUTLIER_IQR_MULTIPLIER = 1.5


def _round(value: float | None) -> float | None:
    return None if value is None else round(float(value), 2)


def describe(values: Iterable[float]) -> dict[str, Any]:
    """Distribution summary of one fare sample, with the outlier report attached."""
    array = np.asarray(list(values), dtype=float)
    array = array[np.isfinite(array)]
    n = int(array.size)
    if n == 0:
        return {
            "n": 0,
            "mean": None, "median": None, "min": None, "max": None, "std": None,
            "p25": None, "p50": None, "p75": None, "p90": None, "iqr": None,
            "outlier_count": 0, "outlier_pct": None,
            "trimmed_n": 0, "trimmed_mean": None, "trimmed_median": None,
            "insufficient": True,
        }

    p25, p50, p75, p90 = (float(np.quantile(array, q)) for q in (0.25, 0.50, 0.75, 0.90))
    iqr = p75 - p25
    low, high = p25 - OUTLIER_IQR_MULTIPLIER * iqr, p75 + OUTLIER_IQR_MULTIPLIER * iqr
    outliers = (array < low) | (array > high)

    trimmed = array[(array >= np.quantile(array, 0.01)) & (array <= np.quantile(array, 0.99))]
    if trimmed.size == 0:  # a tiny sample can fall entirely outside its own 1–99 % band
        trimmed = array

    return {
        "n": n,
        "mean": _round(array.mean()),
        "median": _round(p50),
        "min": _round(array.min()),
        "max": _round(array.max()),
        "std": _round(array.std(ddof=1)) if n > 1 else None,
        "p25": _round(p25),
        "p50": _round(p50),
        "p75": _round(p75),
        "p90": _round(p90),
        "iqr": _round(iqr),
        "outlier_count": int(outliers.sum()),
        "outlier_pct": round(float(outliers.mean() * 100), 2),
        "trimmed_n": int(trimmed.size),
        "trimmed_mean": _round(trimmed.mean()),
        "trimmed_median": _round(float(np.median(trimmed))),
        "insufficient": n < MIN_OBSERVATIONS,
    }


def group_describe(groups: np.ndarray, values: np.ndarray,
                   *, min_observations: int = MIN_OBSERVATIONS) -> list[dict[str, Any]]:
    """One summary per distinct group, ordered by descending sample size then group name.

    Groups below ``min_observations`` are kept and labelled; they are never dropped.
    """
    out: list[dict[str, Any]] = []
    for group in np.unique(groups):
        mask = groups == group
        row = {"group": str(group), **describe(values[mask])}
        row["evidence_status"] = _evidence_status(int(mask.sum()), min_observations)
        out.append(row)
    out.sort(key=lambda item: (-item["n"], item["group"]))
    return out


def _evidence_status(n: int, minimum: int) -> str:
    if n < minimum:
        return "insufficient"
    if n < 100:
        return "limited"
    if n < 500:
        return "moderate"
    return "strong"


def margin_label(median: float | None, reference_median: float | None,
                 n: int, *, band: float = 0.10) -> str:
    """Evidence label for a comparison, never a claim that a group is cheaper in general."""
    if median is None or reference_median in (None, 0) or n < MIN_OBSERVATIONS:
        return "insufficient_evidence"
    ratio = float(median) / float(reference_median)
    if ratio < 1.0 - band:
        return "lower_historical_median"
    if ratio > 1.0 + band:
        return "higher_historical_median"
    return "similar_historical_distribution"


__all__ = [
    "MIN_OBSERVATIONS",
    "OUTLIER_IQR_MULTIPLIER",
    "describe",
    "group_describe",
    "margin_label",
]
