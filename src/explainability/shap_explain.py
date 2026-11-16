"""SHAP explanations for the selected tree-based model.

SHAP values are additive attributions of the model's output for a specific row. They explain the
*model*, not the airline's pricing policy — the report repeats this distinction.

Falls back gracefully (and says so) when the selected model is not tree-based.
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
from src.models.feature_spec import MODEL_FEATURES, TARGET

log = get_logger("shap")
plt.rcParams.update({"figure.dpi": 110, "font.size": 9})


def _source_of(name: str, features: list[str]) -> str:
    if name.startswith("num__"):
        return name.split("num__", 1)[1]
    if name.startswith("cat__"):
        rest = name.split("cat__", 1)[1]
        for f in sorted(features, key=len, reverse=True):
            if rest.startswith(f + "_"):
                return f
        return rest
    return name


def run(sample_rows: int = 2000) -> dict[str, Any]:
    import shap

    cfg = load_config()
    model_dir = Path(cfg["_repo_root"]) / "models" / "phase3"
    fig_dir = Path(cfg["_repo_root"]) / "reports" / "phase3" / "figures"
    rep_dir = Path(cfg["_repo_root"]) / "reports" / "phase3"
    fig_dir.mkdir(parents=True, exist_ok=True)

    pipeline = joblib.load(model_dir / "best_model.joblib")
    prep = pipeline.named_steps["prep"]
    estimator = pipeline.named_steps["model"]

    feat = pd.read_parquet(path_of(cfg, "features_dir") / "feature_dataset.parquet")
    test = feat[feat["split"] == "test"]
    sample = test.sample(min(sample_rows, len(test)), random_state=42)
    X_raw = sample[MODEL_FEATURES]
    X = prep.transform(X_raw)
    # pandas 3 keeps str dtypes through imputation, so the sparse matrix can arrive as dtype=object;
    # SHAP's internal isnan check rejects that. Coerce to a dense float matrix before explaining.
    X = X.toarray() if hasattr(X, "toarray") else np.asarray(X)
    X = np.asarray(X, dtype=np.float64)
    names = np.asarray(prep.get_feature_names_out())

    try:
        if hasattr(estimator, "get_booster") or estimator.__class__.__name__ in (
                "RandomForestRegressor", "ExtraTreesRegressor", "GradientBoostingRegressor",
                "XGBRegressor", "LGBMRegressor", "CatBoostRegressor", "HistGradientBoostingRegressor"):
            explainer = shap.TreeExplainer(estimator)
        else:
            raise TypeError(f"{estimator.__class__.__name__} is not a tree model; SHAP skipped")
        shap_values = explainer.shap_values(X)
        if isinstance(shap_values, list):
            shap_values = shap_values[0]
        shap_values = np.asarray(shap_values)
        if shap_values.ndim == 3:
            shap_values = shap_values[:, :, 0]
    except Exception as exc:  # noqa: BLE001
        msg = f"SHAP unavailable for this model: {type(exc).__name__}: {exc}"
        log.warning(msg)
        (rep_dir / "shap_status.json").write_text(json.dumps({"available": False, "reason": msg}, indent=2))
        return {"available": False, "reason": msg}

    X_dense = X
    mean_abs = np.abs(shap_values).mean(axis=0)
    order = np.argsort(mean_abs)[::-1][:15]

    # 1. summary (beeswarm) on the top transformed features
    try:
        fig = plt.figure(figsize=(7.2, 4.8))
        shap.summary_plot(shap_values, X_dense, feature_names=names, max_display=15, show=False,
                          plot_size=None)
        plt.title("SHAP summary — top 15 encoded features", fontsize=10)
        fig.savefig(fig_dir / "shap_summary.png", bbox_inches="tight")
        plt.close("all")
    except Exception as exc:  # noqa: BLE001
        log.warning("summary plot failed: %s", exc)

    # 2. aggregated bar plot per source feature (interpretable)
    src = np.array([_source_of(n, MODEL_FEATURES) for n in names])
    agg = (pd.DataFrame({"feature": src, "mean_abs_shap": mean_abs})
           .groupby("feature")["mean_abs_shap"].sum().sort_values(ascending=False).reset_index())
    agg["share_pct"] = (100 * agg["mean_abs_shap"] / agg["mean_abs_shap"].sum()).round(2)
    agg.to_csv(rep_dir / "shap_feature_importance.csv", index=False)
    fig, ax = plt.subplots(figsize=(6.8, 4.4))
    top = agg.head(15).iloc[::-1]
    ax.barh(top["feature"], top["mean_abs_shap"], color="#2b6cb0", alpha=0.9)
    ax.set_xlabel("mean |SHAP| (INR)")
    ax.set_title("SHAP contribution aggregated per input feature")
    fig.savefig(fig_dir / "shap_bar.png", bbox_inches="tight")
    plt.close(fig)

    # 3. one individual prediction explained (waterfall)
    idx = int(np.argmax(np.abs(shap_values).sum(axis=1)))
    example = {
        "row_index_in_sample": idx,
        "actual_fare": float(sample[TARGET].to_numpy()[idx]),
        "predicted_fare": float(pipeline.predict(X_raw.iloc[[idx]])[0]),
        "top_contributions": [],
    }
    contributions = sorted(zip(names, shap_values[idx]), key=lambda t: abs(t[1]), reverse=True)[:10]
    example["top_contributions"] = [
        {"feature": str(n), "source_feature": _source_of(str(n), MODEL_FEATURES),
         "shap_value_inr": round(float(v), 2),
         "input_value": (str(X_raw.iloc[idx][_source_of(str(n), MODEL_FEATURES)])
                         if _source_of(str(n), MODEL_FEATURES) in X_raw.columns else None)}
        for n, v in contributions
    ]
    try:
        fig = plt.figure(figsize=(7.4, 4.6))
        shap.plots._waterfall.waterfall_legacy(
            explainer.expected_value if np.ndim(explainer.expected_value) == 0 else float(np.ravel(explainer.expected_value)[0]),
            shap_values[idx], feature_names=names, max_display=12, show=False)
        plt.title("Individual prediction explanation (largest absolute SHAP sum)", fontsize=10)
        fig.savefig(fig_dir / "shap_waterfall.png", bbox_inches="tight")
        plt.close("all")
    except Exception as exc:  # noqa: BLE001
        log.warning("waterfall failed: %s", exc)

    status = {
        "available": True,
        "explainer": type(explainer).__name__,
        "sample_rows": int(len(sample)),
        "top_source_features": agg.head(10).to_dict(orient="records"),
        "example_prediction": example,
        "caveat": "SHAP explains the model's output for these inputs. It is not causal: airline, "
                  "cabin and booking window are correlated with unobserved demand and inventory.",
    }
    (rep_dir / "shap_status.json").write_text(json.dumps(status, indent=2, default=str))
    log.info("SHAP written for %d rows; top: %s", len(sample),
             ", ".join(agg.head(5)["feature"].tolist()))
    return status


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, default=str)[:2000])
