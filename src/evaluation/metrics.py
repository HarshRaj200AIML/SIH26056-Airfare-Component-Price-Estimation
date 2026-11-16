"""Regression metrics used by every model in Phase 3 (one definition, no per-model variation)."""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def regression_metrics(y_true, y_pred) -> dict[str, float]:
    """MAE, RMSE, R², MAPE, MdAPE, p90 absolute error, bias.

    MAPE is reported with a caveat: it is unstable for small fares and undefined at zero. This corpus has
    a minimum fare of 1,105 INR, so it is computable, but MdAPE (median) is the more robust companion and
    p90 error shows the tail a user actually experiences.
    """
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    err = y_pred - y_true
    abs_err = np.abs(err)
    nonzero = y_true != 0
    ape = np.where(nonzero, abs_err / np.where(nonzero, y_true, 1.0), np.nan) * 100.0
    ss_res = float(np.sum(err ** 2))
    ss_tot = float(np.sum((y_true - y_true.mean()) ** 2))
    return {
        "n": int(len(y_true)),
        "mae": round(float(abs_err.mean()), 4),
        "rmse": round(float(np.sqrt(np.mean(err ** 2))), 4),
        "r2": round(1.0 - ss_res / ss_tot, 6) if ss_tot else float("nan"),
        "mape_pct": round(float(np.nanmean(ape)), 4) if np.isfinite(ape).any() else float("nan"),
        "mdape_pct": round(float(np.nanmedian(ape)), 4) if np.isfinite(ape).any() else float("nan"),
        "p90_abs_error": round(float(np.quantile(abs_err, 0.90)), 4),
        "bias_mean_error": round(float(err.mean()), 4),
    }


def error_by_group(y_true, y_pred, groups: pd.Series, min_rows: int = 50) -> pd.DataFrame:
    """MAE / RMSE / bias per level of a grouping column (small groups are dropped, not hidden)."""
    frame = pd.DataFrame({"y": np.asarray(y_true, float), "p": np.asarray(y_pred, float),
                          "g": np.asarray(groups)})
    rows = []
    for level, sub in frame.groupby("g", dropna=False):
        if len(sub) < min_rows:
            continue
        err = sub["p"] - sub["y"]
        rows.append({
            "group": str(level),
            "n": len(sub),
            "mae": round(float(err.abs().mean()), 2),
            "rmse": round(float(np.sqrt((err ** 2).mean())), 2),
            "bias": round(float(err.mean()), 2),
            "median_actual": round(float(sub["y"].median()), 2),
            "median_predicted": round(float(sub["p"].median()), 2),
        })
    return pd.DataFrame(rows).sort_values("mae", ascending=False).reset_index(drop=True)


def improvement_over(baseline_mae: float, model_mae: float) -> float:
    """Percentage MAE reduction vs a baseline (positive = better)."""
    if not baseline_mae:
        return float("nan")
    return round(100.0 * (baseline_mae - model_mae) / baseline_mae, 2)
