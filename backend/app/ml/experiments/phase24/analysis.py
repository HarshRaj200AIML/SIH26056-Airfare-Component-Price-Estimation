"""Comparison, ensembles and cross-validation for Phase 24.

Weights and configurations are chosen on validation data only. The test split is touched exclusively
by `evaluate_frozen`, which is called after selection is frozen, and its numbers are never fed back
into a choice.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

from src.models.feature_spec import GROUP_KEY, MODEL_FEATURES, TARGET

from .config import CV_FOLDS, CV_ROWS, ENSEMBLE_WEIGHT_STEP, SEED
from .metrics import extended_metrics

COMPARISON_COLUMNS = [
    "experiment_id", "model_label", "model_family", "stage",
    "val_mae", "val_rmse", "val_r2", "val_mape_pct", "val_p90",
    "val_bias", "val_hb_business_mae", "val_hb_business_bias",
    "test_mae", "test_rmse", "test_r2", "test_mape_pct", "test_p90", "test_bias",
    "test_hb_business_mae", "test_hb_business_bias",
    "fit_seconds", "inference_ms_per_1000", "model_bytes", "status",
]


def _hb(record: dict[str, Any], key: str) -> float | None:
    block = record.get(key) or {}
    if isinstance(block, dict) and "mae" in block:
        return block.get("mae")
    return None


def comparison_row(record: dict[str, Any]) -> dict[str, Any]:
    val = record.get("metrics_validation") or {}
    test = record.get("metrics_test") or {}
    timings = record.get("timings") or {}
    artifact = record.get("artifact") or {}
    hb_val = record.get("route_cabin_validation") or {}
    hb_test = record.get("route_cabin_test", {}).get("Hyderabad-Bangalore|Business") or {}
    return {
        "experiment_id": record.get("experiment_id"),
        "model_label": record.get("model_label"),
        "model_family": record.get("model_family"),
        "stage": record.get("stage"),
        "val_mae": val.get("mae"), "val_rmse": val.get("rmse"), "val_r2": val.get("r2"),
        "val_mape_pct": val.get("mape_pct"), "val_p90": val.get("p90_abs_error"),
        "val_bias": val.get("bias_mean_error"),
        "val_hb_business_mae": hb_val.get("mae") if "mae" in hb_val else None,
        "val_hb_business_bias": hb_val.get("bias_mean_error") if "bias" not in hb_val else hb_val.get("bias"),
        "test_mae": test.get("mae"), "test_rmse": test.get("rmse"), "test_r2": test.get("r2"),
        "test_mape_pct": test.get("mape_pct"), "test_p90": test.get("p90_abs_error"),
        "test_bias": test.get("bias_mean_error"),
        "test_hb_business_mae": hb_test.get("mae"),
        "test_hb_business_bias": hb_test.get("bias_mean_error"),
        "fit_seconds": timings.get("fit_seconds"),
        "inference_ms_per_1000": timings.get("inference_ms_per_1000"),
        "model_bytes": artifact.get("bytes"),
        "status": record.get("status"),
    }


def comparison_table(records: Iterable[dict[str, Any]]) -> pd.DataFrame:
    rows = [comparison_row(r) for r in records if r.get("status") == "completed"]
    if not rows:
        return pd.DataFrame(columns=COMPARISON_COLUMNS)
    return pd.DataFrame(rows)[COMPARISON_COLUMNS].sort_values("val_mae", na_position="last")


def rank_candidates(records: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Selection order: validation MAE, tie-break validation RMSE. Test metrics are ignored here."""
    ok = [r for r in records if r.get("status") == "completed" and r.get("metrics_validation")]
    return sorted(ok, key=lambda r: (r["metrics_validation"]["mae"], r["metrics_validation"]["rmse"]))


# ------------------------------------------------------------------ ensembles


def blend(preds: list[np.ndarray], weights: list[float]) -> np.ndarray:
    total = sum(weights)
    if total <= 0:
        raise ValueError("ensemble weights must sum to a positive number")
    stacked = np.vstack(preds)
    return np.average(stacked, axis=0, weights=weights)


def best_blend_weights(val_preds: dict[str, np.ndarray], y_val: np.ndarray,
                       step: float = ENSEMBLE_WEIGHT_STEP) -> dict[str, Any]:
    """Grid over pairwise weights on VALIDATION only (no test data is involved)."""
    names = list(val_preds)
    if len(names) != 2:
        raise ValueError("pairwise weight search expects exactly two models")
    grid = np.arange(0.0, 1.0 + 1e-9, step)
    best = {"weights": None, "mae": float("inf")}
    for w in grid:
        pred = blend([val_preds[names[0]], val_preds[names[1]]], [float(w), float(1 - w)])
        mae = float(np.mean(np.abs(pred - y_val)))
        if mae < best["mae"] - 1e-12:
            best = {"weights": {names[0]: round(float(w), 2), names[1]: round(float(1 - w), 2)},
                    "mae": mae}
    return best


# ------------------------------------------------------------------ cross-validation


def group_cv_mae(candidate: dict[str, Any], train: pd.DataFrame, rows: int = CV_ROWS,
                 folds: int = CV_FOLDS, seed: int = SEED) -> dict[str, Any]:
    """GroupKFold MAE on a deterministic training subsample. Never touches validation or test."""
    from .runner import build_model

    sample = train.sample(n=min(rows, len(train)), random_state=seed).reset_index(drop=True)
    X, y, groups = sample[MODEL_FEATURES], sample[TARGET].to_numpy(float), sample[GROUP_KEY].to_numpy()
    splitter = GroupKFold(n_splits=folds)
    scores: list[float] = []
    for train_idx, hold_idx in splitter.split(X, y, groups):
        model = build_model(candidate)
        model.fit(X.iloc[train_idx], y[train_idx])
        pred = model.predict(X.iloc[hold_idx])
        scores.append(float(np.mean(np.abs(pred - y[hold_idx]))))
    return {
        "folds": folds, "rows": len(sample), "seed": seed,
        "mae_fold": [round(s, 4) for s in scores],
        "mae_mean": round(float(np.mean(scores)), 4),
        "mae_std": round(float(np.std(scores)), 4),
        "note": "GroupKFold on the training partition only; folds are not independent test sets",
    }


def evaluate_frozen(pipeline, frame: pd.DataFrame) -> dict[str, Any]:
    pred = pipeline.predict(frame[MODEL_FEATURES])
    return extended_metrics(frame[TARGET], pred)
