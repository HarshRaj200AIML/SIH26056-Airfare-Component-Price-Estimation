"""Isolated forecasting experiments for Phase 26.

There is no timestamp in the corpus, so **no time-series forecast is attempted**. What is tested is
the scientifically supported question: can a conditional fare model that includes the booking window
beat the active Phase 3 Random Forest on recorded held-out rows, and can quantile regression give a
defensible spread?

Protocol (documented in ``docs/phase_26/05_FORECAST_RESEARCH.md``):

* only the recorded train split is fitted; validation is used for calibration/selection and test only
  for reporting;
* the Phase 3 preprocessing is reused by cloning the served pipeline's transformer steps, so no
  feature schema is changed;
* a bounded, deterministic subsample (``SAMPLE_ROWS``) keeps runtime and memory predictable;
* one experiment additionally holds out six entire routes to measure route generalisation;
* every artifact lives under ``models/phase26/experiments`` and is never loaded by serving.
"""

from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.pipeline import Pipeline

from src.models.feature_spec import MODEL_FEATURES

SAMPLE_ROWS = 120_000
SEED = 26
HOLDOUT_ROUTES = (
    "Hyderabad-Bangalore",
    "Delhi-Kolkata",
    "Chennai-Bangalore",
    "Kolkata-Chennai",
    "Mumbai-Hyderabad",
    "Bangalore-Kolkata",
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _metrics(y: np.ndarray, pred: np.ndarray) -> dict[str, Any]:
    residual = pred - y
    ss_res = float(np.sum(residual ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    return {
        "n": int(y.size),
        "mae": round(float(np.mean(np.abs(residual))), 4),
        "rmse": round(float(np.sqrt(np.mean(residual ** 2))), 4),
        "r2": round(1 - ss_res / ss_tot, 6) if ss_tot else None,
        "mean_residual": round(float(residual.mean()), 4),
    }


def _by_cabin(frame: pd.DataFrame, y: np.ndarray, pred: np.ndarray) -> list[dict[str, Any]]:
    cabins = frame["class"].astype(str).to_numpy(object)
    return [
        {"cabin": cabin, **_metrics(y[cabins == cabin], pred[cabins == cabin])}
        for cabin in sorted(np.unique(cabins))
    ]


def _worst_routes(frame: pd.DataFrame, y: np.ndarray, pred: np.ndarray,
                  limit: int = 5) -> list[dict[str, Any]]:
    route = (frame["source_city"].astype(str) + "-" + frame["destination_city"].astype(str)) \
        .to_numpy(object)
    rows = [{"route": group, **_metrics(y[route == group], pred[route == group])}
            for group in np.unique(route)]
    rows.sort(key=lambda item: item["mae"], reverse=True)
    return rows[:limit]


def _transformer(pipeline: Pipeline) -> Pipeline:
    """Everything but the fitted estimator, cloned from the served pipeline."""
    return Pipeline(pipeline.steps[:-1])


def _sample(frame: pd.DataFrame, n: int) -> pd.DataFrame:
    if len(frame) <= n:
        return frame
    return frame.sample(n=n, random_state=SEED)


def _matrix(transformer: Pipeline, frame: pd.DataFrame) -> np.ndarray:
    """Encoded features as a dense array (the Phase 3 encoder emits a sparse matrix)."""
    encoded = transformer.transform(frame[MODEL_FEATURES])
    return encoded.toarray() if hasattr(encoded, "toarray") else np.asarray(encoded)


def _fit_estimator(estimator: Any, train: pd.DataFrame, transformer: Pipeline) -> tuple[Any, float]:
    matrix = _matrix(transformer, train)
    started = time.perf_counter()
    estimator.fit(matrix, train["price"].to_numpy(float))
    return estimator, round(time.perf_counter() - started, 2)


def run(pipeline: Pipeline, train: pd.DataFrame, validation: pd.DataFrame,
        test: pd.DataFrame, artifacts_dir: Path) -> dict[str, Any]:
    """Fit the bounded experiments and return their records (models saved alongside)."""
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    # The served pipeline's fitted transformer is reused as-is: same encoding, same feature order.
    fitted = _transformer(pipeline)
    sampled_train = _sample(train, SAMPLE_ROWS)
    records: list[dict[str, Any]] = []

    y_val = validation["price"].to_numpy(float)
    y_test = test["price"].to_numpy(float)
    global_val = np.asarray(pipeline.predict(validation[MODEL_FEATURES]), dtype=float)
    global_test = np.asarray(pipeline.predict(test[MODEL_FEATURES]), dtype=float)

    base_record = {
        "experiment_id": "p26_phase3_reference",
        "model_name": "Phase 3 Random Forest (reference, not refitted)",
        "status": "reference",
        "status_active_model": "active",
        "family": "random_forest",
        "configuration": "served Phase 3 pipeline",
        "train_rows": len(train),
        "validation_rows": len(validation),
        "test_rows": len(test),
        "validation": _metrics(y_val, global_val),
        "test": _metrics(y_test, global_test),
        "by_cabin_test": _by_cabin(test, y_test, global_test),
        "worst_routes_test": _worst_routes(test, y_test, global_test),
        "limitations": "none beyond the active model's documented limits",
    }
    records.append(base_record)

    # ---------------------------------------------------------------- E1 conditional median model
    median_model = HistGradientBoostingRegressor(
        loss="squared_error", max_iter=160, learning_rate=0.08, max_depth=None,
        min_samples_leaf=40, l2_regularization=0.1, random_state=SEED,
    )
    median_model, fit_seconds = _fit_estimator(median_model, sampled_train, fitted)
    pred_val = median_model.predict(_matrix(fitted, validation))
    pred_test = median_model.predict(_matrix(fitted, test))
    median_path = artifacts_dir / "p26_hgb_median" / "model.joblib"
    median_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(median_model, median_path, compress=3)
    records.append({
        "experiment_id": "p26_hgb_median",
        "model_name": "HistGradientBoostingRegressor (squared error)",
        "status": "completed",
        "status_active_model": "experimental_not_active",
        "family": "hist_gradient_boosting",
        "configuration": (
            f"loss=squared_error, max_iter=160, learning_rate=0.08, min_samples_leaf=40, "
            f"l2=0.1, train sample {len(sampled_train)} of {len(train)}"
        ),
        "train_rows": len(sampled_train),
        "validation_rows": len(validation),
        "test_rows": len(test),
        "fit_seconds": fit_seconds,
        "validation": _metrics(y_val, pred_val),
        "test": _metrics(y_test, pred_test),
        "by_cabin_test": _by_cabin(test, y_test, pred_test),
        "worst_routes_test": _worst_routes(test, y_test, pred_test),
        "artifact": {"path": median_path.as_posix(), "sha256": _sha256(median_path),
                     "bytes": median_path.stat().st_size},
        "limitations": (
            "conditional fare model on recorded rows, not a forecast; fitted on a deterministic "
            "subsample; never served"
        ),
    })
    median_delta = records[1]["validation"]["mae"] - records[0]["validation"]["mae"]
    records[1]["validation_delta_vs_active_mae"] = round(median_delta, 4)
    records[1]["better_than_active_on_validation"] = bool(median_delta < 0)

    # Conformal widths from validation residuals, coverage measured once on test. The test rows
    # never influence the width, so the coverage below is an evaluation, not a tuning result.
    conformal: dict[str, Any] = {}
    validation_residual = np.abs(pred_val - y_val)
    for level in (0.80, 0.90):
        rank = min(1.0, np.ceil((len(validation_residual) + 1) * level) / len(validation_residual))
        width = float(np.quantile(validation_residual, rank, method="higher"))
        covered = np.abs(pred_test - y_test) <= width
        conformal[f"{int(level * 100)}"] = {
            "half_width_inr": round(width, 2),
            "coverage_pct": round(float(covered.mean() * 100), 2),
            "calibration_rows": int(validation_residual.size),
            "evaluation_rows": int(y_test.size),
        }
    records[1]["conformal_calibration"] = conformal

    # ---------------------------------------------------------------- E2 quantile spread
    quantile_models: dict[str, Any] = {}
    quantile_metrics: dict[str, Any] = {}
    for quantile, name in ((0.1, "p10"), (0.9, "p90")):
        model = HistGradientBoostingRegressor(
            loss="quantile", quantile=quantile, max_iter=140, learning_rate=0.08,
            min_samples_leaf=60, l2_regularization=0.1, random_state=SEED,
        )
        model, fit_s = _fit_estimator(model, sampled_train, fitted)
        quantile_models[name] = model
        low = model.predict(_matrix(fitted, test))
        quantile_metrics[name] = {"fit_seconds": fit_s, "test": _metrics(y_test, low)}

    low_test = quantile_models["p10"].predict(_matrix(fitted, test))
    high_test = quantile_models["p90"].predict(_matrix(fitted, test))
    width = high_test - low_test
    coverage = float(((y_test >= low_test) & (y_test <= high_test)).mean() * 100)
    records.append({
        "experiment_id": "p26_hgb_quantile",
        "model_name": "HistGradientBoostingRegressor (quantile P10/P90)",
        "status": "completed",
        "status_active_model": "experimental_not_active",
        "family": "hist_gradient_boosting_quantile",
        "configuration": (
            "two quantile models (0.1, 0.9), max_iter=140, learning_rate=0.08, "
            f"train sample {len(sampled_train)}"
        ),
        "train_rows": len(sampled_train),
        "validation_rows": len(validation),
        "test_rows": len(test),
        "quantiles": {
            name: {"fit_seconds": block["fit_seconds"], "test_mae": block["test"]["mae"]}
            for name, block in quantile_metrics.items()
        },
        "test_interval": {
            "nominal_pct": 80,
            "empirical_coverage_pct": round(coverage, 2),
            "mean_width_inr": round(float(width.mean()), 2),
            "median_width_inr": round(float(np.median(width)), 2),
            "p90_width_inr": round(float(np.quantile(width, 0.90)), 2),
            "negative_width_rows": int((width < 0).sum()),
        },
        "by_cabin_test": [
            _quantile_cabin(test, y_test, low_test, high_test, cabin)
            for cabin in sorted(test["class"].astype(str).unique())
        ],
        "limitations": (
            "P10/P90 are model-conditional quantile estimates on recorded rows, not guaranteed "
            "future bounds; the crossing-rate and coverage are reported as measured"
        ),
    })
    for name, model in quantile_models.items():
        path = artifacts_dir / "p26_hgb_quantile" / f"{name}.joblib"
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(model, path, compress=3)

    # ---------------------------------------------------------------- E3 route holdout
    route_all = (train["source_city"].astype(str) + "-" + train["destination_city"].astype(str))
    holdout_mask_train = route_all.isin(HOLDOUT_ROUTES).to_numpy()
    route_holdout_train = _sample(train[~holdout_mask_train], SAMPLE_ROWS)
    holdout_val = validation[
        (validation["source_city"].astype(str) + "-" + validation["destination_city"].astype(str))
        .isin(HOLDOUT_ROUTES).to_numpy()]
    holdout_test = test[
        (test["source_city"].astype(str) + "-" + test["destination_city"].astype(str))
        .isin(HOLDOUT_ROUTES).to_numpy()]
    holdout_model = HistGradientBoostingRegressor(
        loss="squared_error", max_iter=160, learning_rate=0.08, min_samples_leaf=40,
        l2_regularization=0.1, random_state=SEED,
    )
    holdout_model, fit_s = _fit_estimator(holdout_model, route_holdout_train, fitted)
    y_holdout_test = holdout_test["price"].to_numpy(float)
    pred_holdout = holdout_model.predict(_matrix(fitted, holdout_test))
    active_holdout = np.asarray(pipeline.predict(holdout_test[MODEL_FEATURES]), dtype=float)
    records.append({
        "experiment_id": "p26_hgb_route_holdout",
        "model_name": "HistGradientBoostingRegressor on 24 routes, evaluated on 6 held-out routes",
        "status": "completed",
        "status_active_model": "experimental_not_active",
        "family": "hist_gradient_boosting",
        "configuration": (
            "trained on all routes except the six holdout routes; evaluated on those routes' "
            "validation/test rows with the active model as the comparison"
        ),
        "holdout_routes": list(HOLDOUT_ROUTES),
        "train_rows": len(route_holdout_train),
        "validation_rows": len(holdout_val),
        "test_rows": len(holdout_test),
        "fit_seconds": fit_s,
        "test": _metrics(y_holdout_test, pred_holdout),
        "active_model_test": _metrics(y_holdout_test, active_holdout),
        "test_delta_vs_active_mae": round(
            _metrics(y_holdout_test, pred_holdout)["mae"]
            - _metrics(y_holdout_test, active_holdout)["mae"], 4),
        "limitations": (
            "six routes, recorded rows only; a route-holdout comparison, not a forecast protocol"
        ),
    })

    return {
        "experiments": records,
        "calibration": {
            "artifact": "models/phase26/calibration/conformal_v1.json",
            "version": "phase26-conformal-v1",
            "method": (
                "split-conformal absolute-residual widths calibrated on the validation split and "
                "measured once on the held-out test split; exchangeability assumed"
            ),
            "levels": conformal,
        },
        "sample_rows": len(sampled_train),
        "seed": SEED,
    }


def _quantile_cabin(frame: pd.DataFrame, y: np.ndarray, low: np.ndarray, high: np.ndarray,
                    cabin: str) -> dict[str, Any]:
    mask = frame["class"].astype(str).to_numpy(object) == cabin
    inside = (y[mask] >= low[mask]) & (y[mask] <= high[mask])
    width = high[mask] - low[mask]
    return {
        "cabin": cabin,
        "n": int(mask.sum()),
        "coverage_pct": round(float(inside.mean() * 100), 2),
        "mean_width_inr": round(float(width.mean()), 2),
    }


__all__ = ["HOLDOUT_ROUTES", "SAMPLE_ROWS", "SEED", "run"]
