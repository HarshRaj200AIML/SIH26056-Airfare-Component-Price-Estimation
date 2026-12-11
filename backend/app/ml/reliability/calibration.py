"""Conformal calibration for Phase 25 — split conformal, Mondrian by cabin.

Protocol (documented in ``docs/phase_25/06_CONFORMAL_CALIBRATION.md``):

* calibration residuals come from the **validation** split only;
* coverage is **measured** on the untouched test split and reported per nominal level and per cabin;
* the finite-sample correction uses ``ceil((n + 1) * level) / n`` as the quantile index, which is the
  standard split-conformal guarantee under exchangeability;
* no calibration statistic is computed from test data, and the Phase 3 artefact is never modified.

The function is pure: it receives residuals and returns widths plus their measured coverage.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from .config import COVERAGE_LEVELS


def conformal_quantile(abs_residuals: np.ndarray, level: float) -> float:
    """Finite-sample split-conformal quantile of absolute residuals."""
    values = np.sort(np.asarray(abs_residuals, dtype=float))
    if values.size == 0:
        raise ValueError("cannot calibrate on an empty residual sample")
    if not 0.0 < level < 1.0:
        raise ValueError("level must be strictly between 0 and 1")
    n = values.size
    rank = math.ceil((n + 1) * level)
    if rank > n:
        # The level is not attainable with this sample size; the honest answer is the maximum
        # observed residual, reported with ``attainable: False`` by the caller.
        return float(values[-1])
    return float(values[rank - 1])


def calibrate(abs_residuals: np.ndarray, *, levels: tuple[float, ...] = COVERAGE_LEVELS
              ) -> dict[str, Any]:
    """Widths for each nominal level, plus whether each level is attainable at this sample size."""
    residuals = np.asarray(abs_residuals, dtype=float)
    n = int(residuals.size)
    if n == 0:
        raise ValueError("cannot calibrate on an empty residual sample")
    widths: dict[str, dict[str, Any]] = {}
    for level in levels:
        rank = math.ceil((n + 1) * level) if n else 0
        widths[f"{level:.2f}"] = {
            "half_width_inr": round(conformal_quantile(residuals, level), 2),
            "attainable": bool(rank <= n),
        }
    return {"n_calibration": n, "levels": widths}


def coverage_block(abs_residuals: np.ndarray, half_width: float) -> dict[str, Any]:
    """Measured coverage of one width on one evaluation sample."""
    residuals = np.asarray(abs_residuals, dtype=float)
    if residuals.size == 0:
        return {"n": 0, "coverage_pct": None, "mean_width_inr": None}
    return {
        "n": int(residuals.size),
        "coverage_pct": round(float((residuals <= float(half_width)).mean() * 100.0), 2),
        "mean_width_inr": round(2.0 * float(half_width), 2),
    }


def study(calibration: dict[str, np.ndarray], evaluation: dict[str, np.ndarray], *,
          levels: tuple[float, ...] = COVERAGE_LEVELS) -> dict[str, Any]:
    """Per-cabin Mondrian calibration with measured coverage on the evaluation residuals.

    ``calibration`` and ``evaluation`` map a cabin to that cabin's absolute residuals. Every cabin
    present in calibration gets its own width; a cabin missing from evaluation is reported with
    ``coverage_pct: None`` instead of an invented number.
    """
    cabins = sorted(calibration)
    per_cabin = {}
    for cabin in cabins:
        fitted = calibrate(calibration[cabin], levels=levels)
        cabins_block: dict[str, Any] = {
            "n_calibration": fitted["n_calibration"],
            "levels": {},
        }
        for label, entry in fitted["levels"].items():
            evaluation_residuals = evaluation.get(cabin, np.empty(0))
            cabins_block["levels"][label] = {
                **entry,
                "coverage": coverage_block(evaluation_residuals, entry["half_width_inr"])
                if entry["half_width_inr"] is not None else {"n": 0, "coverage_pct": None,
                                                             "mean_width_inr": None},
            }
        per_cabin[cabin] = cabins_block

    overall: dict[str, Any] = {}
    for label in (f"{level:.2f}" for level in levels):
        pooled_cal = np.concatenate([calibration[c] for c in cabins]) if cabins else np.empty(0)
        entry = calibrate(pooled_cal, levels=levels)["levels"][label] if pooled_cal.size else {
            "half_width_inr": None, "attainable": False}
        pooled_eval = np.concatenate([evaluation[c] for c in sorted(evaluation)]) \
            if evaluation else np.empty(0)
        overall[label] = {
            **entry,
            "coverage": coverage_block(pooled_eval, entry["half_width_inr"])
            if entry["half_width_inr"] is not None else {"n": 0, "coverage_pct": None,
                                                         "mean_width_inr": None},
        }
    return {"levels": [f"{level:.2f}" for level in levels], "overall": overall,
            "by_cabin": per_cabin}


__all__ = ["calibrate", "conformal_quantile", "coverage_block", "study"]
