"""Prediction uncertainty via split conformal prediction.

Method: absolute-residual conformal, calibrated on the **validation** split and evaluated on the
**test** split. For a nominal 80% interval the half-width is the 80th percentile of validation absolute
residuals; the empirical test coverage is then *measured*, not assumed.

Assumption stated explicitly: exchangeability between calibration and test rows. The Phase 2 split is
group-disjoint and random within one corpus, so exchangeability is plausible — but it would NOT hold
across a time shift, and no time-based claim is made.

Intervals are estimates of model error, not guaranteed airfare ranges.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from src.config import get_logger, load_config, path_of, write_json
from src.models.feature_spec import MODEL_FEATURES, TARGET

log = get_logger("uncertainty")
NOMINAL = 0.80


def fit_conformal() -> dict[str, Any]:
    cfg = load_config()
    model_dir = Path(cfg["_repo_root"]) / "models" / "phase3"
    pipeline = joblib.load(model_dir / "best_model.joblib")
    feat = pd.read_parquet(path_of(cfg, "features_dir") / "feature_dataset.parquet")
    val = feat[feat["split"] == "validation"]
    test = feat[feat["split"] == "test"]

    pred_val = pipeline.predict(val[MODEL_FEATURES])
    resid_val = np.abs(val[TARGET].to_numpy(float) - pred_val)
    # finite-sample correction for split conformal: ceil((n+1)(1-alpha))/n quantile
    n = len(resid_val)
    level = min(1.0, np.ceil((n + 1) * NOMINAL) / n)
    q = float(np.quantile(resid_val, level))

    # Mondrian (per-cabin) calibration: a single global width is badly miscalibrated here because
    # absolute error scales with fare level (Business fares are several times Economy fares).
    val_cabin = val["class"].to_numpy()
    q_by_cabin: dict[str, float] = {}
    for cabin in np.unique(val_cabin):
        res = resid_val[val_cabin == cabin]
        lvl = min(1.0, np.ceil((len(res) + 1) * NOMINAL) / len(res))
        q_by_cabin[str(cabin)] = round(float(np.quantile(res, lvl)), 2)

    pred_test = pipeline.predict(test[MODEL_FEATURES])
    y_test = test[TARGET].to_numpy(float)
    test_cabin = test["class"].to_numpy()
    width = np.array([q_by_cabin.get(str(c), q) for c in test_cabin])
    lower = np.clip(pred_test - width, 1.0, None)
    upper = pred_test + width
    covered = (y_test >= lower) & (y_test <= upper)

    # also report the single global-width variant for comparison
    g_lower, g_upper = np.clip(pred_test - q, 1.0, None), pred_test + q
    g_covered = (y_test >= g_lower) & (y_test <= g_upper)

    by_cabin = {}
    # .indices gives POSITIONAL indices into `test`; .groups would give original parquet labels
    for cabin, idx in test.groupby("class").indices.items():
        key = str(cabin)
        by_cabin[key] = {
            "n": int(len(idx)),
            "half_width_inr": q_by_cabin.get(key, round(q, 2)),
            "coverage_pct": round(100 * float(covered[idx].mean()), 2),
            "global_width_coverage_pct": round(100 * float(g_covered[idx].mean()), 2),
            "mean_width_inr": round(float((upper[idx] - lower[idx]).mean()), 2),
        }

    result = {
        "method": "split conformal, absolute residuals, Mondrian-calibrated by cabin",
        "calibration_split": "validation",
        "evaluation_split": "test",
        "nominal_coverage": NOMINAL,
        "quantile_level_used": round(level, 6),
        "half_width_inr": round(q, 2),
        "half_width_by_cabin": q_by_cabin,
        "empirical_coverage_pct": round(100 * float(covered.mean()), 2),
        "global_width_coverage_pct": round(100 * float(g_covered.mean()), 2),
        "mean_interval_width_inr": round(float((upper - lower).mean()), 2),
        "median_interval_width_inr": round(float(np.median(upper - lower)), 2),
        "global_width_mean_interval_width_inr": round(float((g_upper - g_lower).mean()), 2),
        "coverage_by_cabin": by_cabin,
        "assumption": "exchangeability of calibration and test rows; no temporal guarantee",
        "caveat": "an interval expresses model error on this corpus, not a guaranteed airfare range",
        "n_calibration": int(n),
        "n_evaluation": int(len(y_test)),
    }
    write_json(result, model_dir / "conformal.json")

    fig_dir = Path(cfg["_repo_root"]) / "reports" / "phase3" / "figures"
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6.6, 3.6))
    widths = pd.Series(upper - lower).clip(upper=200000)
    ax.hist(widths, bins=80, color="#2b6cb0", alpha=0.85)
    ax.axvline(result["mean_interval_width_inr"], color="#b7791f", lw=1.2,
               label=f"mean width ₹{result['mean_interval_width_inr']:,.0f}")
    ax.set_xlabel("Interval width (INR)"); ax.set_ylabel("Rows")
    ax.set_title(f"{int(NOMINAL*100)}% conformal interval widths — measured coverage "
                 f"{result['empirical_coverage_pct']}%")
    ax.legend(fontsize=8)
    fig_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(fig_dir / "conformal_interval_widths.png", bbox_inches="tight")
    plt.close(fig)

    log.info("conformal: half-width ₹%.2f | empirical coverage %.2f%% (nominal %.0f%%)",
             q, result["empirical_coverage_pct"], NOMINAL * 100)
    (Path(cfg["_repo_root"]) / "reports" / "phase3" / "uncertainty.json").write_text(
        json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    print(json.dumps(fit_conformal(), indent=2))
