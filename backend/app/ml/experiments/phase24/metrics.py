"""Phase 24 metrics: the Phase 3 definitions plus the extras Phase 24 requires.

`regression_metrics` is imported from `src.evaluation.metrics`, so MAE/RMSE/R²/MAPE/MdAPE/P90/bias are
byte-for-byte the same definitions the active model was evaluated with. Everything added here
(median absolute error, maximum error, under/over-prediction rates, error quantiles) is additive.

MAPE policy (documented, and the reason it is reported next to MdAPE):
    APE_i = |y_i - ŷ_i| / |y_i| * 100   for y_i != 0
    MAPE  = mean(APE_i) over rows with y_i != 0; rows with y_i == 0 are excluded, and
            `mape_excluded_rows` states how many were excluded (this corpus has none: min fare 1,105).
MAPE is not "accuracy"; it is a percentage error and is unstable for small fares.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.evaluation.metrics import regression_metrics


def absolute_errors(y_true, y_pred) -> np.ndarray:
    return np.abs(np.asarray(y_pred, float) - np.asarray(y_true, float))


def extended_metrics(y_true, y_pred) -> dict[str, Any]:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    base = regression_metrics(y_true, y_pred)
    err = y_pred - y_true
    abs_err = np.abs(err)
    nonzero = y_true != 0
    excluded = int((~nonzero).sum())
    mape = float("nan")
    if nonzero.any():
        mape = float(np.mean(abs_err[nonzero] / np.abs(y_true[nonzero])) * 100.0)
    return {
        **base,
        "mape_pct": round(mape, 4),
        "mape_excluded_rows": excluded,
        "median_abs_error": round(float(np.median(abs_err)), 4),
        "max_abs_error": round(float(abs_err.max()), 4),
        "p50_abs_error": round(float(np.quantile(abs_err, 0.50)), 4),
        "p95_abs_error": round(float(np.quantile(abs_err, 0.95)), 4),
        "p99_abs_error": round(float(np.quantile(abs_err, 0.99)), 4),
        "median_residual": round(float(np.median(err)), 4),
        "underprediction_rate": round(float((err < 0).mean()), 6),
        "overprediction_rate": round(float((err > 0).mean()), 6),
        "exact_hit_rate": round(float((err == 0).mean()), 6),
    }


def segment_metrics(y_true, y_pred, groups: pd.Series, min_rows: int = 50) -> pd.DataFrame:
    """Per-level metrics with sample counts; groups below `min_rows` are returned but flagged."""
    frame = pd.DataFrame({"y": np.asarray(y_true, float), "p": np.asarray(y_pred, float),
                          "g": np.asarray(groups)})
    rows = []
    for level, sub in frame.groupby("g", dropna=False):
        err = sub["p"].to_numpy() - sub["y"].to_numpy()
        n = len(sub)
        base = regression_metrics(sub["y"].to_numpy(), sub["p"].to_numpy())
        rows.append({
            "group": str(level),
            "n": n,
            "sufficient_sample": n >= min_rows,
            "mae": round(float(np.abs(err).mean()), 4),
            "rmse": round(float(np.sqrt((err ** 2).mean())), 4),
            "bias": round(float(err.mean()), 4),
            "mape_pct": base["mape_pct"],
            "p90_abs_error": round(float(np.quantile(np.abs(err), 0.90)), 4),
            "median_actual": round(float(sub["y"].median()), 2),
            "median_predicted": round(float(sub["p"].median()), 2),
        })
    return pd.DataFrame(rows).sort_values(["sufficient_sample", "mae"], ascending=[False, False]).reset_index(drop=True)


def segment_frame(test: pd.DataFrame, y_pred) -> pd.DataFrame:
    """All Phase 24 segment dimensions, as one tidy frame keyed by row."""
    pred = np.asarray(y_pred, float)
    actual = test["price"].to_numpy(float)
    abs_err = np.abs(pred - actual)

    days = pd.cut(pd.to_numeric(test["days_left"], errors="coerce"),
                  bins=[-1, 3, 7, 14, 30, 60, np.inf],
                  labels=["0-3", "4-7", "8-14", "15-30", "31-60", "60+"]).astype(str)
    duration = pd.cut(pd.to_numeric(test["duration_minutes"], errors="coerce"),
                      bins=[-1, 90, 180, 360, 720, np.inf],
                      labels=["<=90m", "91-180m", "181-360m", "361-720m", ">720m"]).astype(str)
    bands = pd.qcut(actual, q=4, labels=["Q1_cheapest", "Q2", "Q3", "Q4_priciest"]).astype(str)
    route = test["source_city"].astype(str) + "-" + test["destination_city"].astype(str)

    return pd.DataFrame({
        "actual": actual, "predicted": pred, "abs_error": abs_err,
        "residual": pred - actual,
        "airline": test["airline"].astype(str),
        "source": test["source_city"].astype(str),
        "destination": test["destination_city"].astype(str),
        "route": route,
        "cabin": test["class"].astype(str),
        "days_left_group": days,
        "duration_group": duration,
        "price_band": bands,
    })


def all_segments(frame: pd.DataFrame) -> dict[str, pd.DataFrame]:
    out = {}
    for dim in ("airline", "source", "destination", "route", "cabin",
                "days_left_group", "duration_group", "price_band"):
        out[dim] = segment_metrics(frame["actual"], frame["predicted"], frame[dim])
    return out


def route_cabin_metrics(frame: pd.DataFrame, route: str, cabin: str) -> dict[str, Any] | None:
    """One route+cabin slice, or None when it is absent (never invented)."""
    sub = frame[(frame["route"] == route) & (frame["cabin"] == cabin)]
    if sub.empty:
        return None
    metrics = extended_metrics(sub["actual"], sub["predicted"])
    return {"route": route, "cabin": cabin, **metrics}
