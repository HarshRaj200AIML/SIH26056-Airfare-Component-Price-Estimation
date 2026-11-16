"""Feature importance: built-in (impurity/gain), permutation, and a feature-impact table.

Feature importance is a statement about the fitted model's use of inputs. It is **not** evidence of
causation: a fare may move with `days_left` in this corpus without days_left *causing* the price move
(demand and revenue management drive both). The report says this explicitly.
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
from sklearn.inspection import permutation_importance

from src.config import get_logger, load_config, path_of
from src.models.feature_spec import MODEL_FEATURES, TARGET

log = get_logger("importance")
plt.rcParams.update({"figure.dpi": 110, "axes.grid": True, "grid.alpha": 0.25,
                     "axes.spines.top": False, "axes.spines.right": False, "font.size": 9,
                     "figure.autolayout": True})


def run(n_repeats: int = 5, sample_rows: int = 6000) -> dict[str, Any]:
    cfg = load_config()
    model_dir = Path(cfg["_repo_root"]) / "models" / "phase3"
    pipeline = joblib.load(model_dir / "best_model.joblib")
    feat = pd.read_parquet(path_of(cfg, "features_dir") / "feature_dataset.parquet")
    test = feat[feat["split"] == "test"].sample(
        min(sample_rows, int((feat["split"] == "test").sum())), random_state=42)

    X, y = test[MODEL_FEATURES], test[TARGET].to_numpy(float)

    # 1. permutation importance on raw inputs (model-agnostic, honest about correlated features)
    result = permutation_importance(pipeline, X, y, n_repeats=n_repeats, random_state=42,
                                    scoring="neg_mean_absolute_error", n_jobs=-1)
    perm = pd.DataFrame({
        "feature": MODEL_FEATURES,
        "perm_importance_mae_increase": result.importances_mean,
        "perm_importance_std": result.importances_std,
    }).sort_values("perm_importance_mae_increase", ascending=False).reset_index(drop=True)

    # 2. built-in importance when the estimator exposes it
    builtin = None
    estimator = pipeline.named_steps["model"]
    if hasattr(estimator, "feature_importances_"):
        try:
            names = pipeline.named_steps["prep"].get_feature_names_out()
            imp = estimator.feature_importances_
            builtin = (pd.DataFrame({"transformed_feature": names, "importance": imp})
                       .sort_values("importance", ascending=False).reset_index(drop=True))
        except Exception as exc:  # noqa: BLE001
            log.warning("built-in importance unavailable: %s", exc)

    table = perm.copy()
    if builtin is not None:
        # aggregate one-hot columns back to their source feature for comparability
        def source_of(name: str) -> str:
            if name.startswith("num__"):
                return name.split("num__", 1)[1]
            if name.startswith("cat__"):
                rest = name.split("cat__", 1)[1]
                for f in sorted(MODEL_FEATURES, key=len, reverse=True):
                    if rest.startswith(f + "_"):
                        return f
                return rest
        agg = (builtin.assign(feature=builtin["transformed_feature"].map(source_of))
               .groupby("feature")["importance"].sum().rename("builtin_importance"))
        table = table.merge(agg, on="feature", how="left")
        builtin.to_csv(Path(cfg["_repo_root"]) / "reports" / "phase3" /
                       "builtin_importance_transformed.csv", index=False)

    table["perm_share_pct"] = (100 * table["perm_importance_mae_increase"] /
                              table["perm_importance_mae_increase"].sum()).round(2)
    out_csv = Path(cfg["_repo_root"]) / "reports" / "phase3" / "feature_importance.csv"
    table.to_csv(out_csv, index=False)

    fig_dir = Path(cfg["_repo_root"]) / "reports" / "phase3" / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    top = table.head(15).iloc[::-1]
    fig, ax = plt.subplots(figsize=(6.8, 4.6))
    ax.barh(top["feature"], top["perm_importance_mae_increase"], color="#2b6cb0", alpha=0.9,
            xerr=top["perm_importance_std"], error_kw={"lw": 0.8, "ecolor": "#4a5568"})
    ax.set_xlabel("Increase in MAE when feature is shuffled (INR)")
    ax.set_title("Permutation importance (test, 5 repeats)")
    fig.savefig(fig_dir / "permutation_importance.png", bbox_inches="tight")
    plt.close(fig)

    summary = {
        "method": "permutation importance (neg_mean_absolute_error), test sample",
        "n_repeats": n_repeats,
        "sample_rows": int(len(test)),
        "top_features": table.head(10)[["feature", "perm_importance_mae_increase", "perm_share_pct"]]
        .to_dict(orient="records"),
        "near_zero_features": table.loc[table["perm_importance_mae_increase"] <= 0.01, "feature"].tolist(),
        "caveat": "importance describes this model's use of inputs; it is not causal evidence, and "
                  "correlated features share credit arbitrarily",
    }
    (Path(cfg["_repo_root"]) / "reports" / "phase3" / "feature_importance_summary.json").write_text(
        json.dumps(summary, indent=2))
    log.info("importance written: %s", out_csv)
    print(table.head(10).to_string(index=False))
    return summary


if __name__ == "__main__":
    run()
