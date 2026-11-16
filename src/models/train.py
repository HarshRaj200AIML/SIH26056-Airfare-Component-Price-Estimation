"""Train one Phase 3 model end to end and persist its artefact + metrics.

    python -m src.models.train --model xgboost --tune
    python -m src.models.train --model dummy

Each invocation:
  1. loads the Phase 2 feature dataset and the persisted split assignment;
  2. optionally runs a bounded RandomizedSearchCV (GroupKFold, 60k-row training subsample);
  3. refits the winning configuration on the FULL training partition;
  4. evaluates on validation and test, measuring fit and predict time;
  5. writes models/phase3/candidates/<model>.joblib and <model>.json.

Nothing here touches the test split for model selection.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import ExtraTreesRegressor, GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Lasso, LinearRegression, Ridge
from sklearn.model_selection import GroupKFold, cross_val_score

from src.config import get_logger, load_config, path_of, write_json
from src.evaluation.metrics import regression_metrics
from src.models.feature_spec import GROUP_KEY, MODEL_FEATURES, TARGET, audit_features
from src.models.preprocessing import LogTargetRegressor, build_pipeline, feature_names
from src.models.tune import make_search, search_budget

log = get_logger("train")
SEED = 42

try:
    from xgboost import XGBRegressor
    HAS_XGB = True
except Exception:  # noqa: BLE001
    HAS_XGB = False
try:
    from lightgbm import LGBMRegressor
    HAS_LGB = True
except Exception:  # noqa: BLE001
    HAS_LGB = False
try:
    from catboost import CatBoostRegressor
    HAS_CAT = True
except Exception:  # noqa: BLE001
    HAS_CAT = False


def model_registry(seed: int = SEED) -> dict[str, dict[str, Any]]:
    """name -> {factory, scale_numeric, tuned, family}."""
    reg: dict[str, dict[str, Any]] = {
        "dummy": {"factory": lambda: DummyRegressor(strategy="median"), "scale": False,
                  "tuned": False, "family": "baseline"},
        "linear": {"factory": lambda: LinearRegression(), "scale": True,
                   "tuned": False, "family": "baseline"},
        "ridge": {"factory": lambda: Ridge(alpha=1.0, random_state=seed), "scale": True,
                  "tuned": True, "family": "baseline"},
        "lasso": {"factory": lambda: Lasso(alpha=1.0, max_iter=5000, random_state=seed), "scale": True,
                  "tuned": True, "family": "baseline"},
        "random_forest": {"factory": lambda: RandomForestRegressor(
            n_estimators=120, min_samples_leaf=4, max_features=0.5, max_depth=20,
            n_jobs=2, random_state=seed), "scale": False,
            "tuned": True, "family": "bagging"},
        "extra_trees": {"factory": lambda: ExtraTreesRegressor(
            n_estimators=120, min_samples_leaf=4, max_features=0.5, max_depth=20,
            n_jobs=2, random_state=seed), "scale": False,
            "tuned": True, "family": "bagging"},
        "gradient_boosting": {"factory": lambda: GradientBoostingRegressor(
            n_estimators=60, max_depth=3, learning_rate=0.1, subsample=0.6, random_state=seed),
            "scale": False, "tuned": True, "family": "boosting"},
    }
    if HAS_XGB:
        reg["xgboost"] = {"factory": lambda: XGBRegressor(
            n_estimators=300, max_depth=6, learning_rate=0.08, subsample=0.8, colsample_bytree=0.8,
            reg_lambda=1.0, tree_method="hist", n_jobs=-1, random_state=seed,
            objective="reg:squarederror"), "scale": False, "tuned": True, "family": "boosting"}
    if HAS_LGB:
        reg["lightgbm"] = {"factory": lambda: LGBMRegressor(
            n_estimators=300, learning_rate=0.08, num_leaves=63, min_child_samples=20,
            n_jobs=-1, random_state=seed, verbose=-1), "scale": False, "tuned": True,
            "family": "boosting"}
    if HAS_CAT:
        reg["catboost"] = {"factory": lambda: CatBoostRegressor(
            iterations=300, depth=6, learning_rate=0.1, l2_leaf_reg=3.0, random_seed=seed,
            verbose=0, thread_count=-1, allow_writing_files=False), "scale": False,
            "tuned": True, "family": "boosting"}
    return reg


def load_splits(cfg: dict):
    feat = pd.read_parquet(path_of(cfg, "features_dir") / "feature_dataset.parquet")
    audit = audit_features(list(feat.columns))
    train = feat[feat["split"] == "train"].reset_index(drop=True)
    val = feat[feat["split"] == "validation"].reset_index(drop=True)
    test = feat[feat["split"] == "test"].reset_index(drop=True)
    log.info("splits: train=%d val=%d test=%d | %d model features", len(train), len(val), len(test),
             audit["n_features"])
    return feat, train, val, test, audit


def _subsample(df: pd.DataFrame, n: int, seed: int) -> pd.DataFrame:
    return df.sample(n=min(n, len(df)), random_state=seed).reset_index(drop=True)


def train_model(name: str, tune: bool = False, log_target: bool = False,
                seed: int = SEED) -> dict[str, Any]:
    cfg = load_config()
    reg = model_registry(seed)
    if name not in reg:
        raise SystemExit(f"unknown model '{name}'. available: {sorted(reg)}")
    spec = reg[name]

    _, train, val, test, audit = load_splits(cfg)
    Xtr, ytr = train[MODEL_FEATURES], train[TARGET].to_numpy(float)
    Xva, yva = val[MODEL_FEATURES], val[TARGET].to_numpy(float)
    Xte, yte = test[MODEL_FEATURES], test[TARGET].to_numpy(float)
    groups = train[GROUP_KEY].to_numpy()

    estimator = spec["factory"]()
    if log_target and name != "dummy":
        estimator = LogTargetRegressor(estimator)
    pipeline = build_pipeline(estimator, scale_numeric=spec["scale"])
    log.info("model=%s scale_numeric=%s log_target=%s", name, spec["scale"], log_target)

    search_info: dict[str, Any] = {}
    if tune and spec["tuned"]:
        budget = search_budget(name)
        sample = _subsample(train, budget["rows"], seed)
        search = make_search(build_pipeline(spec["factory"]() if not log_target else
                                            LogTargetRegressor(spec["factory"]()),
                                            scale_numeric=spec["scale"]),
                             name, sample[GROUP_KEY].to_numpy(), seed=seed)
        if search is not None:
            t0 = time.perf_counter()
            search.fit(sample[MODEL_FEATURES], sample[TARGET].to_numpy(float))
            elapsed = time.perf_counter() - t0
            best = {k: (v.item() if hasattr(v, "item") else v) for k, v in search.best_params_.items()}
            pipeline.set_params(**best)
            search_info = {
                "tuned": True,
                "search": "RandomizedSearchCV",
                "n_iter": search.n_iter,
                "cv_folds": search.cv.get_n_splits() if hasattr(search.cv, "get_n_splits") else None,
                "search_rows": int(len(sample)),
                "best_params": best,
                "cv_mae_mean": round(float(-search.best_score_), 4),
                "cv_seconds": round(elapsed, 2),
            }
            write_json({**search_info,
                        "cv_results": [{k: (v[i] if not isinstance(v, np.ndarray) else v[i])
                                        for k, v in search.cv_results_.items()
                                        if k in ("params", "mean_test_score", "std_test_score")}
                                       for i in range(len(search.cv_results_["params"]))]},
                       path_of(cfg, "manifests_dir").parent / "phase3" / "tuning" / f"{name}.json")
            log.info("tuned: %s (cv MAE %.2f, %.1fs)", best, -search.best_score_, elapsed)

    # ---- refit on the full training partition --------------------------------
    t0 = time.perf_counter()
    pipeline.fit(Xtr, ytr)
    fit_seconds = time.perf_counter() - t0
    log.info("refit on full train done in %.1fs", fit_seconds)

    # ---- inference timing ---------------------------------------------------
    t0 = time.perf_counter()
    pred_test = pipeline.predict(Xte)
    pred_seconds = time.perf_counter() - t0
    pred_val = pipeline.predict(Xva)

    metrics = {
        "model": name,
        "family": spec["family"],
        "target_transform": "log1p" if log_target else "identity",
        "n_features_in": len(MODEL_FEATURES),
        "n_features_out": len(feature_names(pipeline)),
        "fit_seconds": round(fit_seconds, 2),
        "predict_seconds_test": round(pred_seconds, 4),
        "predict_ms_per_1000_rows": round(1000 * pred_seconds / max(len(Xte), 1) * 1000, 3),
        "validation": regression_metrics(yva, pred_val),
        "test": regression_metrics(yte, pred_test),
        "params": {k: (v.item() if hasattr(v, "item") else v)
                   for k, v in pipeline.named_steps["model"].get_params(deep=True).items()
                   if not k.startswith("estimator__") or log_target},
        "search": search_info or {"tuned": False},
        "seed": seed,
        "train_rows": int(len(train)),
        "audit": audit,
    }

    # cross-validation reference for untuned baselines (tuned models already carry a CV estimate)
    if not search_info:
        cv = GroupKFold(n_splits=3).split(np.zeros(len(train)), groups=groups)
        scores = cross_val_score(build_pipeline(spec["factory"]() if not log_target else
                                                LogTargetRegressor(spec["factory"]()),
                                                scale_numeric=spec["scale"]),
                                 Xtr, ytr, groups=groups, cv=cv,
                                 scoring="neg_mean_absolute_error", n_jobs=-1)
        metrics["cv_mae_mean"] = round(float(-scores.mean()), 4)
        metrics["cv_mae_std"] = round(float(scores.std()), 4)
        metrics["cv_folds"] = [round(float(-s), 4) for s in scores]

    out_dir = Path(cfg["_repo_root"]) / "models" / "phase3" / "candidates"
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = f"{name}_log1p" if log_target else name
    import joblib
    joblib.dump(pipeline, out_dir / f"{tag}.joblib", compress=3)
    write_json(metrics, out_dir / f"{tag}.json")
    log.info("saved %s | test MAE %.2f RMSE %.2f R2 %.5f | fit %.1fs",
             tag, metrics["test"]["mae"], metrics["test"]["rmse"], metrics["test"]["r2"], fit_seconds)
    return metrics


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Train one Phase 3 model")
    ap.add_argument("--model", required=True)
    ap.add_argument("--tune", action="store_true")
    ap.add_argument("--log-target", action="store_true")
    ap.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args(argv)
    m = train_model(args.model, tune=args.tune, log_target=args.log_target, seed=args.seed)
    print(json.dumps({k: m[k] for k in ("model", "target_transform", "fit_seconds",
                                        "predict_ms_per_1000_rows")}, indent=2))
    print(json.dumps({"validation": m["validation"], "test": m["test"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
