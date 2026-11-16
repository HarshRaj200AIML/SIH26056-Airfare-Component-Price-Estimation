"""Model diagnostics: residual analysis, per-group error, comparison charts.

All figures are written to reports/phase3/figures and all tables to reports/phase3/*.csv.
Runs against the selected model so the diagnostics describe what would actually be deployed.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.config import get_logger, load_config, path_of
from src.evaluation.metrics import error_by_group, regression_metrics
from src.models.feature_spec import MODEL_FEATURES, TARGET

log = get_logger("analyze")
plt.rcParams.update({"figure.dpi": 110, "axes.grid": True, "grid.alpha": 0.25,
                     "axes.spines.top": False, "axes.spines.right": False, "font.size": 9,
                     "figure.autolayout": True})
ACCENT, INK, ALT = "#2b6cb0", "#1f2d3d", "#b7791f"


def _save(fig, path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return str(path)


def load_best(cfg: dict):
    model_dir = Path(cfg["_repo_root"]) / "models" / "phase3"
    pipeline = joblib.load(model_dir / "best_model.joblib")
    meta = json.loads((model_dir / "model_metadata.json").read_text())
    feat = pd.read_parquet(path_of(cfg, "features_dir") / "feature_dataset.parquet")
    test = feat[feat["split"] == "test"].reset_index(drop=True)
    val = feat[feat["split"] == "validation"].reset_index(drop=True)
    return pipeline, meta, feat, val, test


def run() -> dict[str, Any]:
    cfg = load_config()
    pipeline, meta, feat, val, test = load_best(cfg)
    fig_dir = Path(cfg["_repo_root"]) / "reports" / "phase3" / "figures"
    rep_dir = Path(cfg["_repo_root"]) / "reports" / "phase3"

    y_test = test[TARGET].to_numpy(float)
    pred_test = pipeline.predict(test[MODEL_FEATURES])
    resid = pred_test - y_test
    abs_err = np.abs(resid)
    out: dict[str, Any] = {"selected": meta["selected_model_key"],
                           "test_metrics": regression_metrics(y_test, pred_test)}

    # 1. actual vs predicted -------------------------------------------------
    sample = pd.DataFrame({"y": y_test, "p": pred_test}).sample(
        min(12000, len(y_test)), random_state=42)
    fig, ax = plt.subplots(figsize=(4.8, 4.6))
    ax.scatter(sample["y"], sample["p"], s=5, alpha=0.25, color=ACCENT, edgecolors="none")
    lim = [0, float(max(sample["y"].max(), sample["p"].max()))]
    ax.plot(lim, lim, "--", color=INK, lw=1, label="perfect prediction")
    ax.set_xlabel("Actual fare (INR)"); ax.set_ylabel("Predicted fare (INR)")
    ax.set_title("Actual vs predicted (test)"); ax.legend(fontsize=7)
    out["fig_actual_vs_pred"] = _save(fig, fig_dir / "actual_vs_predicted.png")

    # 2. residual distribution ----------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    axes[0].hist(resid, bins=80, color=ACCENT, alpha=0.85)
    axes[0].axvline(0, color=INK, lw=1)
    axes[0].set_title("Residual distribution (pred - actual)"); axes[0].set_xlabel("Residual (INR)")
    axes[1].hist(abs_err, bins=80, color=ALT, alpha=0.85)
    axes[1].set_yscale("log"); axes[1].set_title("Absolute error (log count)")
    axes[1].set_xlabel("|error| (INR)")
    out["fig_residuals"] = _save(fig, fig_dir / "residual_distribution.png")

    # 3. residual vs predicted ----------------------------------------------
    fig, ax = plt.subplots(figsize=(5.6, 3.8))
    ax.scatter(sample["p"], (sample["p"] - sample["y"]), s=5, alpha=0.25, color=ACCENT,
               edgecolors="none")
    ax.axhline(0, color=INK, lw=1)
    ax.set_xlabel("Predicted fare (INR)"); ax.set_ylabel("Residual (INR)")
    ax.set_title("Residual vs predicted — check for heteroscedasticity")
    out["fig_resid_vs_pred"] = _save(fig, fig_dir / "residual_vs_predicted.png")

    # 4. error by group -----------------------------------------------------
    tables = {}
    for col, name in (("airline", "airline"), ("class", "cabin"), ("route_id", "route"),
                      ("days_left", "booking_window")):
        t = error_by_group(y_test, pred_test, test[col])
        tables[name] = t
        t.to_csv(rep_dir / f"error_by_{name}.csv", index=False)

    fig, axes = plt.subplots(2, 2, figsize=(10, 6.4))
    for ax, (name, t) in zip(axes.ravel(), tables.items()):
        top = t.head(12)
        ax.barh(top["group"].astype(str), top["mae"], color=ACCENT, alpha=0.9)
        ax.invert_yaxis(); ax.set_xlabel("MAE (INR)"); ax.set_title(f"MAE by {name.replace('_', ' ')}")
    out["fig_error_groups"] = _save(fig, fig_dir / "error_by_group.png")

    # 5. bias by group (systematic over/under-prediction) -------------------
    bias = tables["cabin"][["group", "n", "bias", "median_actual", "median_predicted"]]
    bias.to_csv(rep_dir / "bias_by_cabin.csv", index=False)
    out["bias_by_cabin"] = bias.to_dict(orient="records")

    # 6. booking-window error curve ----------------------------------------
    bw = tables["booking_window"].sort_values("group", key=lambda s: s.astype(int))
    fig, ax = plt.subplots(figsize=(7, 3.4))
    ax.plot(bw["group"].astype(int), bw["mae"], marker="o", ms=2.5, color=ACCENT)
    ax.set_xlabel("days_left"); ax.set_ylabel("MAE (INR)")
    ax.set_title("Error across the booking window")
    out["fig_error_booking_window"] = _save(fig, fig_dir / "error_by_booking_window.png")

    # 7. model comparison chart --------------------------------------------
    comp = pd.read_csv(rep_dir / "model_comparison.csv").sort_values("test_mae")
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    colours = [ALT if k == meta["selected_model_key"] else ACCENT for k in comp["key"]]
    ax.barh(comp["model"], comp["test_mae"], color=colours, alpha=0.9)
    ax.invert_yaxis(); ax.set_xlabel("Test MAE (INR)")
    ax.set_title("Model comparison — test MAE (selected model highlighted)")
    out["fig_model_comparison"] = _save(fig, fig_dir / "model_comparison.png")

    # 8. CV score distribution ---------------------------------------------
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    cv_rows = []
    for path in sorted((Path(cfg["_repo_root"]) / "models" / "phase3" / "candidates").glob("*.json")):
        d = json.loads(path.read_text())
        folds = d.get("cv_folds") or ([d["search"]["cv_mae_mean"]] if d.get("search", {}).get("cv_mae_mean") else [])
        for f in folds:
            cv_rows.append({"model": d["model"], "fold_mae": f})
    cv_df = pd.DataFrame(cv_rows)
    if not cv_df.empty:
        cv_df.to_csv(rep_dir / "cv_scores.csv", index=False)
        order = cv_df.groupby("model")["fold_mae"].median().sort_values().index
        data = [cv_df.loc[cv_df["model"] == m, "fold_mae"].to_numpy() for m in order]
        ax.boxplot(data, orientation="horizontal", tick_labels=list(order), showfliers=False)
        ax.set_xlabel("Fold MAE (INR)"); ax.set_title("Cross-validation MAE distribution")
        out["fig_cv"] = _save(fig, fig_dir / "cv_distribution.png")
    plt.close(fig)

    # 9. worst-case diagnostics --------------------------------------------
    worst = pd.DataFrame({
        "row_id": test["row_id"], "airline": test["airline"], "class": test["class"],
        "route": test["route_id"], "days_left": test["days_left"],
        "actual": y_test, "predicted": np.round(pred_test, 2),
        "abs_error": np.round(abs_err, 2),
    }).sort_values("abs_error", ascending=False).head(200)
    worst.to_csv(rep_dir / "worst_predictions.csv", index=False)

    out["error_share_top1pct"] = round(
        100 * np.sort(abs_err)[-max(1, len(abs_err) // 100):].sum() / abs_err.sum(), 2)
    out["median_abs_error"] = round(float(np.median(abs_err)), 2)
    out["share_within_10pct"] = round(100 * float(np.mean(abs_err <= 0.10 * y_test)), 2)
    out["share_within_20pct"] = round(100 * float(np.mean(abs_err <= 0.20 * y_test)), 2)
    (rep_dir / "diagnostics.json").write_text(json.dumps(out, indent=2, default=str))
    log.info("diagnostics written | test MAE %.2f | within 10%%: %.2f%% | within 20%%: %.2f%%",
             out["test_metrics"]["mae"], out["share_within_10pct"], out["share_within_20pct"])
    return out


if __name__ == "__main__":
    run()
