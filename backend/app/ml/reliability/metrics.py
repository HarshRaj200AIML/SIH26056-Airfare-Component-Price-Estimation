"""Segment error metrics for Phase 25 — pure functions over arrays.

The metric definitions are the Phase 3/24 ones (MAE, RMSE, bias, P90 absolute error, MdAPE is not
recomputed here because MAPE is unstable on small fares). Everything added for Phase 25 is a
descriptive statistic of the recorded residuals: median absolute error, mean/median residual,
under/over-prediction share and empirical interval coverage.

A segment's sample count never changes: rows below the threshold are reported and flagged, never
dropped or smoothed.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from .config import (
    MATERIAL_BIAS_RATIO,
    MIN_OBSERVATIONS,
    WEAK_MAE_MULTIPLIER,
    evidence_status,
)


def _round(value: float | None, digits: int = 4) -> float | None:
    if value is None or not math.isfinite(value):
        return None
    return round(float(value), digits)


def metric_row(y_true: np.ndarray, y_pred: np.ndarray, *,
               half_width: np.ndarray | None = None,
               global_mae: float | None = None,
               min_observations: int = MIN_OBSERVATIONS) -> dict[str, Any]:
    """Every statistic Phase 25 reports for one segment (or for the whole corpus)."""
    y = np.asarray(y_true, dtype=float)
    p = np.asarray(y_pred, dtype=float)
    if y.size != p.size:
        raise ValueError("y_true and y_pred must have the same length")
    if y.size == 0:
        return {
            "n": 0, "mae": None, "rmse": None, "median_abs_error": None,
            "p90_abs_error": None, "mean_residual": None, "median_residual": None,
            "underprediction_pct": None, "overprediction_pct": None,
            "coverage_pct": None, "mean_interval_width": None,
            "evidence_status": "insufficient", "reliability_status": "insufficient",
            "reliability_category": "INSUFFICIENT_EVIDENCE",
        }
    err = p - y
    abs_err = np.abs(err)
    n = int(y.size)
    mae = float(abs_err.mean())
    rmse = float(np.sqrt(np.mean(err ** 2)))
    coverage = None
    width = None
    if half_width is not None:
        hw = np.asarray(half_width, dtype=float)
        if hw.size == n:
            coverage = round(float((abs_err <= hw).mean() * 100.0), 2)
            width = round(float((2 * hw).mean()), 2)

    bucket = evidence_status(n)
    weak = bool(global_mae and mae > WEAK_MAE_MULTIPLIER * float(global_mae))
    bias = float(err.mean())
    bias_ratio = abs(bias) / mae if mae > 0 else 0.0
    if bucket == "insufficient":
        reliability_status = "insufficient"
        category = "INSUFFICIENT_EVIDENCE"
    elif weak:
        reliability_status = "weak"
        category = "LOW"
    elif bucket == "limited" or bias_ratio >= MATERIAL_BIAS_RATIO:
        reliability_status = "acceptable"
        category = "MODERATE"
    else:
        reliability_status = "acceptable"
        category = "HIGH"

    return {
        "n": n,
        "mae": _round(mae),
        "rmse": _round(rmse),
        "median_abs_error": _round(float(np.median(abs_err))),
        "p90_abs_error": _round(float(np.quantile(abs_err, 0.90))),
        "mean_residual": _round(bias),
        "median_residual": _round(float(np.median(err))),
        "underprediction_pct": round(float((err < 0).mean() * 100.0), 2),
        "overprediction_pct": round(float((err > 0).mean() * 100.0), 2),
        "coverage_pct": coverage,
        "mean_interval_width": width,
        "bias_ratio": round(float(bias_ratio), 4),
        "evidence_status": bucket,
        "reliability_status": reliability_status,
        "reliability_category": category,
    }


def grouped_segments(groups: np.ndarray, y_true: np.ndarray, y_pred: np.ndarray, *,
                     half_width: np.ndarray | None = None,
                     global_mae: float | None = None,
                     min_observations: int = MIN_OBSERVATIONS,
                     ) -> list[dict[str, Any]]:
    """One metric row per group, sorted by descending n then group name.

    Groups are returned even when they are below the threshold, so a reader can see that the
    evidence exists but is thin — the flag is part of the payload.
    """
    g = np.asarray(groups, dtype=object)
    y = np.asarray(y_true, dtype=float)
    p = np.asarray(y_pred, dtype=float)
    hw = None if half_width is None else np.asarray(half_width, dtype=float)
    if g.size != y.size:
        raise ValueError("groups, y_true and y_pred must have the same length")
    uniques: dict[str, list[int]] = {}
    for index, level in enumerate(g):
        uniques.setdefault(str(level), []).append(index)
    rows: list[dict[str, Any]] = []
    for level, indices in uniques.items():
        idx = np.asarray(indices, dtype=int)
        row = metric_row(
            y[idx], p[idx],
            half_width=None if hw is None else hw[idx],
            global_mae=global_mae,
            min_observations=min_observations,
        )
        rows.append({"group": level, **row})
    rows.sort(key=lambda item: (-item["n"], item["group"]))
    return rows


def coverage_at(y_true: np.ndarray, y_pred: np.ndarray, half_width: np.ndarray) -> float:
    """Empirical share of rows whose absolute residual is inside the half-width (percent)."""
    err = np.abs(np.asarray(y_pred, float) - np.asarray(y_true, float))
    hw = np.asarray(half_width, float)
    if err.size == 0:
        raise ValueError("coverage is undefined for an empty sample")
    return round(float((err <= hw).mean() * 100.0), 2)


def describe_errors(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, Any]:
    """Quantiles and shares used by the Hyderabad–Bangalore investigation."""
    y = np.asarray(y_true, float)
    p = np.asarray(y_pred, float)
    err = p - y
    abs_err = np.abs(err)
    return {
        "n": int(y.size),
        "mean_residual": _round(float(err.mean())),
        "median_residual": _round(float(np.median(err))),
        "residual_p05": _round(float(np.quantile(err, 0.05))),
        "residual_p25": _round(float(np.quantile(err, 0.25))),
        "residual_p75": _round(float(np.quantile(err, 0.75))),
        "residual_p95": _round(float(np.quantile(err, 0.95))),
        "abs_error_p50": _round(float(np.quantile(abs_err, 0.50))),
        "abs_error_p90": _round(float(np.quantile(abs_err, 0.90))),
        "abs_error_p99": _round(float(np.quantile(abs_err, 0.99))),
        "underprediction_pct": round(float((err < 0).mean() * 100.0), 2),
        "overprediction_pct": round(float((err > 0).mean() * 100.0), 2),
        "actual_min": _round(float(y.min()), 2),
        "actual_median": _round(float(np.median(y)), 2),
        "actual_max": _round(float(y.max()), 2),
        "predicted_median": _round(float(np.median(p)), 2),
    }


__all__ = ["coverage_at", "describe_errors", "grouped_segments", "metric_row"]
