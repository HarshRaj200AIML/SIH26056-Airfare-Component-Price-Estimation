"""Consolidate candidate runs into one comparison table and select the final model.

Selection rule (documented, applied mechanically): rank by **validation MAE**, tie-break on validation
RMSE. The test split is reported for every candidate but is not used to choose hyperparameters or the
winner. If the validation winner and the test winner differ, that is reported rather than switched to.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from src.config import get_logger, load_config, path_of, write_json
from src.models.feature_spec import CATEGORICAL_FEATURES, MODEL_FEATURES, NUMERIC_FEATURES, TARGET
from src.models.preprocessing import feature_names

log = get_logger("select")
MODEL_VERSION = "phase3-v1.0.0"
DISPLAY = {
    "dummy": "Dummy (median)", "linear": "Linear Regression", "ridge": "Ridge",
    "lasso": "Lasso", "random_forest": "Random Forest", "extra_trees": "Extra Trees",
    "gradient_boosting": "Gradient Boosting", "xgboost": "XGBoost", "lightgbm": "LightGBM",
    "catboost": "CatBoost",
}


def load_candidates(cfg: dict) -> pd.DataFrame:
    cdir = Path(cfg["_repo_root"]) / "models" / "phase3" / "candidates"
    rows = []
    for path in sorted(cdir.glob("*.json")):
        d = json.loads(path.read_text())
        rows.append({
            "key": path.stem,
            "model": DISPLAY.get(d["model"], d["model"]) + (" (log1p target)"
                      if d["target_transform"] == "log1p" else ""),
            "family": d["family"],
            "target_transform": d["target_transform"],
            "val_mae": d["validation"]["mae"],
            "val_rmse": d["validation"]["rmse"],
            "val_r2": d["validation"]["r2"],
            "test_mae": d["test"]["mae"],
            "test_rmse": d["test"]["rmse"],
            "test_r2": d["test"]["r2"],
            "test_mape_pct": d["test"]["mape_pct"],
            "test_mdape_pct": d["test"]["mdape_pct"],
            "test_p90_abs_error": d["test"]["p90_abs_error"],
            "test_bias": d["test"]["bias_mean_error"],
            "fit_seconds": d["fit_seconds"],
            "predict_ms_per_1000": d["predict_ms_per_1000_rows"],
            "cv_mae_mean": d["search"].get("cv_mae_mean", d.get("cv_mae_mean")),
            "cv_mae_std": d["search"].get("cv_mae_std", d.get("cv_mae_std")),
            "tuned": bool(d["search"].get("tuned")),
        })
    return pd.DataFrame(rows)


def select_best(table: pd.DataFrame) -> tuple[pd.Series, list[str]]:
    notes: list[str] = []
    ranked = table.sort_values(["val_mae", "val_rmse"]).reset_index(drop=True)
    best = ranked.iloc[0]
    test_best = table.sort_values(["test_mae"]).iloc[0]
    if test_best["key"] != best["key"]:
        notes.append(
            f"validation winner ({best['key']}) differs from test winner ({test_best['key']}); "
            "the validation winner is kept per protocol, and the disagreement is reported as a "
            "stability signal rather than resolved by peeking at test"
        )
    runner_up = ranked.iloc[1] if len(ranked) > 1 else None
    if runner_up is not None:
        gap_pct = 100 * (runner_up["val_mae"] - best["val_mae"]) / runner_up["val_mae"]
        notes.append(f"validation MAE gap to runner-up ({runner_up['key']}): {gap_pct:.2f}%")
        if abs(gap_pct) < 2 and runner_up["fit_seconds"] < best["fit_seconds"]:
            notes.append("runner-up is within 2% on validation MAE and trains faster — noted for "
                         "deployment trade-off, not applied automatically")
    return best, notes


def main() -> int:
    cfg = load_config()
    table = load_candidates(cfg)
    if table.empty:
        raise SystemExit("no candidate metrics found; train models first")
    table = table.sort_values("val_mae").reset_index(drop=True)
    reports = Path(cfg["_repo_root"]) / "reports" / "phase3"
    reports.mkdir(parents=True, exist_ok=True)
    table.to_csv(reports / "model_comparison.csv", index=False)

    best, notes = select_best(table)
    best_pipeline_path = Path(cfg["_repo_root"]) / "models" / "phase3" / "candidates" / f"{best['key']}.joblib"
    if not best_pipeline_path.exists():
        raise SystemExit(f"missing artefact for selected model: {best_pipeline_path}")
    pipeline = joblib.load(best_pipeline_path)

    out = Path(cfg["_repo_root"]) / "models" / "phase3"
    joblib.dump(pipeline, out / "best_model.joblib", compress=3)

    # ---- feature schema (observed levels + numeric support) -----------------
    feat = pd.read_parquet(path_of(cfg, "features_dir") / "feature_dataset.parquet")
    train = feat[feat["split"] == "train"]
    schema = {
        "model_version": MODEL_VERSION,
        "target": TARGET,
        "numeric_features": NUMERIC_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "all_model_features": MODEL_FEATURES,
        "transformed_feature_count": len(feature_names(pipeline)),
        "categories": {c: sorted(train[c].dropna().astype(str).unique().tolist())
                       for c in CATEGORICAL_FEATURES},
        "numeric_support": {c: {"min": float(train[c].min()), "max": float(train[c].max()),
                                "median": float(train[c].median())}
                            for c in NUMERIC_FEATURES},
        "defaults": {"departure_slot": "Morning", "arrival_slot": "Afternoon"},
        "target_support": {"min": float(train[TARGET].min()), "max": float(train[TARGET].max())},
    }
    write_json(schema, out / "feature_schema.json")

    metadata = {
        "model_version": MODEL_VERSION,
        "selected_model_key": best["key"],
        "display_name": best["model"],
        "family": best["family"],
        "target_transform": best["target_transform"],
        "algorithm_detail": best["key"],
        "training": {
            "train_rows": 210116, "validation_rows": 45004, "test_rows": 45033,
            "features": len(MODEL_FEATURES),
            "split_strategy": "group-disjoint (whole itineraries) 70/15/15, seed 42",
            "cv": "GroupKFold(3) by itinerary_group_id",
            "target": TARGET,
        },
        "selection": {
            "rule": "lowest validation MAE, tie-break validation RMSE; test reported but not used to choose",
            "notes": notes,
        },
        "timings": {"fit_seconds": best["fit_seconds"],
                    "predict_ms_per_1000_rows": best["predict_ms_per_1000"]},
        "metrics": {"validation": json.loads(Path(
            str(Path(cfg["_repo_root"]) / "models" / "phase3" / "candidates" /
                f"{best['key']}.json")).read_text())["validation"],
            "test": json.loads(Path(
                str(Path(cfg["_repo_root"]) / "models" / "phase3" / "candidates" /
                    f"{best['key']}.json")).read_text())["test"]},
        "params": json.loads(Path(str(
            Path(cfg["_repo_root"]) / "models" / "phase3" / "candidates" /
            f"{best['key']}.json")).read_text()).get("params", {}),
        "limitations": [
            "No departure date in the source corpus: no calendar/seasonal effects, no chronological validation.",
            "No booking timestamp: days_left is used exactly as published.",
            "Group-disjoint but not time-based evaluation; no forward-in-time generalisation is claimed.",
            "Single market (6 Indian metros) and a single 2022 collection window.",
            "305 itineraries show different fares at identical published conditions: an irreducible noise floor.",
        ],
        "artifacts": {"pipeline": "models/phase3/best_model.joblib",
                      "feature_schema": "models/phase3/feature_schema.json",
                      "metrics": "models/phase3/model_metrics.json",
                      "comparison": "reports/phase3/model_comparison.csv"},
    }
    write_json(metadata, out / "model_metadata.json")
    write_json({"model_version": MODEL_VERSION, "selected": best["key"],
                "validation": metadata["metrics"]["validation"],
                "test": metadata["metrics"]["test"],
                "candidates": table.to_dict(orient="records")},
               out / "model_metrics.json")

    log.info("selected %s | val MAE %.2f | test MAE %.2f", best["key"], best["val_mae"], best["test_mae"])
    for n in notes:
        log.info("note: %s", n)
    print(table[["model", "val_mae", "test_mae", "test_rmse", "test_r2", "fit_seconds"]]
          .to_string(index=False, float_format=lambda v: f"{v:,.2f}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
