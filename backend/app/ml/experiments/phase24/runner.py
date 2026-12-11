"""Experiment execution: fit, evaluate, measure, persist — under Phase 24's guards.

Guarantees enforced here:
* the Phase 3 artefact hash is re-verified before and after every experiment (it must never change);
* nothing is written outside ``models/phase24`` / ``artifacts/phase_24`` / ``reports/phase24``;
* test metrics are produced only when the caller explicitly freezes a candidate;
* an experiment that raises is recorded as FAILED with its error and no metrics.
"""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from src.models.feature_spec import MODEL_FEATURES, TARGET
from src.models.preprocessing import build_pipeline

from .config import (
    EXPERIMENTS_DIR,
    PHASE3_MODEL_PATH,
    PHASE3_MODEL_SHA256,
    SEED,
    STATUS_EXPERIMENTAL,
    TREE_JOBS,
    Phase24Error,
    assert_isolated_path,
    make_experiment_id,
)
from .fingerprints import sha256_file
from .metrics import all_segments, extended_metrics, route_cabin_metrics, segment_frame


def verify_active_model() -> dict[str, Any]:
    """The active model must be byte-identical; any drift stops the phase."""
    digest = sha256_file(PHASE3_MODEL_PATH)
    if digest != PHASE3_MODEL_SHA256:
        raise Phase24Error(
            f"active Phase 3 model hash changed: {digest} (expected {PHASE3_MODEL_SHA256})"
        )
    return {"path": str(PHASE3_MODEL_PATH.relative_to(PHASE3_MODEL_PATH.parents[2])),
            "sha256": digest, "bytes": PHASE3_MODEL_PATH.stat().st_size, "unchanged": True}


def _utc() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _dense_required(estimator) -> bool:
    """HistGradientBoosting rejects sparse input; nothing else in the grid does."""
    from sklearn.ensemble import HistGradientBoostingRegressor

    return isinstance(estimator, HistGradientBoostingRegressor)


def build_model(candidate: dict[str, Any]):
    """Phase 3 preprocessing + the candidate estimator.

    The Phase 3 module is reused unchanged. For estimators that require dense input the Phase 24
    pipeline asks the one-hot encoder for a dense block: the same 75 transformed features, only the
    matrix storage differs, so the feature contract is untouched.
    """
    estimator = candidate["factory"]()
    pipeline = build_pipeline(estimator, scale_numeric=candidate.get("scale_numeric", False))
    if _dense_required(estimator):
        pipeline.set_params(prep__cat__onehot__sparse_output=False)
    return pipeline


def _inference_ms(pipeline, X: pd.DataFrame, rows: int = 1000) -> float:
    sample = X.iloc[: min(rows, len(X))]
    started = time.perf_counter()
    pipeline.predict(sample)
    elapsed = time.perf_counter() - started
    return round(elapsed / max(len(sample), 1) * 1000.0, 4)


def run_experiment(
    candidate: dict[str, Any],
    train: pd.DataFrame,
    eval_frames: dict[str, pd.DataFrame],
    stage: str,
    *,
    dataset_fp: dict[str, Any],
    schema_fp: dict[str, Any],
    split_fp: dict[str, Any],
    bring_test: bool = False,
    persist_model: bool = True,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Fit one candidate, score it on validation (and test only if frozen) and record everything."""
    verify_active_model()
    experiment_id = make_experiment_id(
        candidate["family"], stage, candidate["hyperparameters"], candidate.get("candidate_id", "")
    )
    record: dict[str, Any] = {
        "experiment_id": experiment_id,
        "candidate_id": candidate.get("candidate_id"),
        "model_family": candidate["family"],
        "model_label": candidate.get("label", candidate["family"]),
        "stage": stage,
        "status": "running",
        "seed": SEED,
        "hyperparameters": candidate["hyperparameters"],
        "notes": candidate.get("notes", ""),
        "dataset_fingerprint": dataset_fp,
        "feature_schema_fingerprint": {"fingerprint": schema_fp["fingerprint"],
                                       "n_features": schema_fp["n_features"]},
        "split_fingerprint": {"counts": split_fp["counts"], "groups_disjoint": split_fp["groups_disjoint"]},
        "train_rows": len(train),
        "started_utc": _utc(),
        "status_active_model": STATUS_EXPERIMENTAL,
        "library_versions": {"python": _py_version(), "numpy": np.__version__,
                             "sklearn": _sklearn_version(), "pandas": pd.__version__},
        "threads": TREE_JOBS,
    }
    folder = EXPERIMENTS_DIR / experiment_id
    try:
        t0 = time.perf_counter()
        pipeline = build_model(candidate)
        X_tr, y_tr = train[MODEL_FEATURES], train[TARGET].to_numpy(float)
        pipeline.fit(X_tr, y_tr)
        fit_seconds = time.perf_counter() - t0

        val = eval_frames["validation"]
        t1 = time.perf_counter()
        val_pred = pipeline.predict(val[MODEL_FEATURES])
        eval_seconds = time.perf_counter() - t1
        record["metrics_validation"] = extended_metrics(val[TARGET], val_pred)
        record["validation_rows"] = len(val)
        record["timings"] = {
            "fit_seconds": round(fit_seconds, 2),
            "validation_predict_seconds": round(eval_seconds, 3),
            "inference_ms_per_1000": _inference_ms(pipeline, X_tr),
        }
        record["segment_validation"] = {
            "cabin": all_segments(segment_frame(val, val_pred))["cabin"].to_dict(orient="records")
        }
        record["route_cabin_validation"] = route_cabin_metrics(
            segment_frame(val, val_pred), "Hyderabad-Bangalore", "Business")

        if bring_test:
            test = eval_frames["test"]
            t2 = time.perf_counter()
            test_pred = pipeline.predict(test[MODEL_FEATURES])
            record["test_predict_seconds"] = round(time.perf_counter() - t2, 3)
            record["metrics_test"] = extended_metrics(test[TARGET], test_pred)
            record["test_rows"] = len(test)
            frame = segment_frame(test, test_pred)
            record["segments_test"] = {k: v.to_dict(orient="records")
                                       for k, v in all_segments(frame).items()}
            record["route_cabin_test"] = {
                "Hyderabad-Bangalore|Business": route_cabin_metrics(
                    frame, "Hyderabad-Bangalore", "Business")
            }
            record["hyderabad_bangalore_business"] = record["route_cabin_test"]["Hyderabad-Bangalore|Business"]

        if persist_model:
            folder.mkdir(parents=True, exist_ok=True)
            model_path = assert_isolated_path(folder / "model.joblib")
            joblib.dump(pipeline, model_path, compress=3)
            record["artifact"] = {
                "path": model_path.relative_to(model_path.parents[3]).as_posix(),
                "sha256": sha256_file(model_path),
                "bytes": model_path.stat().st_size,
                "saved": True,
            }
        else:
            record["artifact"] = {"saved": False, "reason": "screening fit (budget); not persisted"}

        record["status"] = "completed"
        record["memory_note"] = "peak process RSS not instrumented (no psutil in this environment)"
    except Exception as exc:
        record["status"] = "failed"
        record["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        record["completed_utc"] = _utc()
        record["duration_seconds"] = round(
            (datetime.fromisoformat(record["completed_utc"])
             - datetime.fromisoformat(record["started_utc"])).total_seconds(), 2)
        if extra:
            record["extra"] = extra
        _write_record(folder, record, persist_model=persist_model)
        verify_active_model()
    return record


def _write_record(folder: Path, record: dict[str, Any], persist_model: bool) -> None:
    metrics_sidecar = folder / "metrics.json"
    if persist_model:
        folder.mkdir(parents=True, exist_ok=True)
        assert_isolated_path(metrics_sidecar)
    else:
        # screening: write a lightweight record next to the phase cache, not a model folder
        folder.mkdir(parents=True, exist_ok=True)
        assert_isolated_path(folder / "record.json")
    manifest = {
        "experiment_id": record["experiment_id"],
        "model_family": record["model_family"],
        "model_label": record["model_label"],
        "stage": record["stage"],
        "status": record["status"],
        "status_active_model": STATUS_EXPERIMENTAL,
        "artifact": record.get("artifact"),
        "hyperparameters": record["hyperparameters"],
        "dataset_fingerprint": record["dataset_fingerprint"],
        "feature_schema_fingerprint": record["feature_schema_fingerprint"],
        "seed": record["seed"],
        "metrics": {"validation": record.get("metrics_validation"),
                    "test": record.get("metrics_test")},
        "created_utc": record["completed_utc"],
        "error": record.get("error"),
    }
    assert_isolated_path(folder / "manifest.json")
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
    assert_isolated_path(folder / "metrics.json")
    (folder / "metrics.json").write_text(json.dumps({
        "experiment_id": record["experiment_id"],
        "model_family": record["model_family"],
        "stage": record["stage"],
        "validation": record.get("metrics_validation"),
        "test": record.get("metrics_test"),
        "route_cabin_validation": record.get("route_cabin_validation"),
        "route_cabin_test": record.get("route_cabin_test"),
        "status_active_model": STATUS_EXPERIMENTAL,
    }, indent=2, default=str), encoding="utf-8")
    (folder / "record.json").write_text(json.dumps(record, indent=2, default=str), encoding="utf-8")


def _py_version() -> str:
    import platform
    return platform.python_version()


def _sklearn_version() -> str:
    import sklearn
    return sklearn.__version__
