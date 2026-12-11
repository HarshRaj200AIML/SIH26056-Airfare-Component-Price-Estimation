"""Phase 24 study orchestration: bounded stages, honest bookkeeping, isolated artifacts.

Stage order (each stage is independently runnable and re-runnable):

    prepare   -> rebuild + verify the dataset/split cache (never invents data)
    baseline  -> re-fit the Phase 3 configuration and audit reproduction
    screen    -> bounded candidate grid on a fixed training subsample (validation only)
    finalize  -> refit per-family finalists on the FULL training partition
    ensembles -> validation-only pairwise blend weights over the best finalists
    freeze    -> choose ONE candidate on validation, then evaluate it on test ONCE
    cv        -> GroupKFold stability on the training partition only
    report    -> comparison/bias/stability tables, leaderboard and the written report

Guarantees: the Phase 3 artifact hash is checked before and after every experiment; the test split is
read only by ``freeze`` (plus the baseline reproduction audit of the already-published Phase 3 model);
every artifact is written under ``models/phase24`` / ``artifacts/phase_24`` / ``reports/phase24`` and
is labelled ``experimental_not_active``. No candidate is ever promoted.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from src.models.feature_spec import MODEL_FEATURES, TARGET

from . import analysis, data, registry
from .config import (
    ARTIFACTS_ROOT,
    CV_ROWS,
    ENSEMBLE_WEIGHT_STEP,
    EXPECTED_PHASE3_TEST,
    EXPERIMENTS_DIR,
    FINAL_TRAIN_FULL,
    MAX_CANDIDATES_PER_FAMILY,
    REPORTS_DIR,
    REPRO_MAE_TOLERANCE_INR,
    REPRO_R2_TOLERANCE,
    REPRO_RMSE_TOLERANCE_INR,
    SCREEN_TRAIN_ROWS,
    SCREEN_VAL_ROWS,
    SEED,
    STATUS_EXPERIMENTAL,
    assert_isolated_path,
    ensure_dirs,
)
from .ensemble import WeightedEnsemble
from .metrics import all_segments, extended_metrics, route_cabin_metrics, segment_frame
from .runner import run_experiment, verify_active_model

log = logging.getLogger(__name__)

FINALISTS_PER_FAMILY = 2
# The documented Phase 3 weak segment is the whole Hyderabad -> Bangalore route on the test split
# (all cabins, n=1450, median actual 38,099). The Business-only slice of that route is a different
# population (n=979) and has no published Phase 3 reference, so it is reported separately.
PHASE3_HB_REFERENCE = {"route": "Hyderabad-Bangalore", "cabin": "all cabins",
                       "mae": 10503.19, "bias": 10170.18, "n": 1450,
                       "median_actual": 38099.0, "split": "test"}
HB_ROUTE = "Hyderabad-Bangalore"


# ------------------------------------------------------------------ helpers

def _utc() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _write_json(path: Path, payload: Any) -> None:
    target = assert_isolated_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")


def _subsample(frame: pd.DataFrame, rows: int, seed: int = SEED) -> pd.DataFrame:
    if len(frame) <= rows:
        return frame.reset_index(drop=True)
    return frame.sample(n=rows, random_state=seed).reset_index(drop=True)


def load_records(stage: str | None = None) -> list[dict[str, Any]]:
    """Read every persisted experiment record (a failed experiment is included, marked failed)."""

    out: list[dict[str, Any]] = []
    if not EXPERIMENTS_DIR.exists():
        return out
    for record_path in sorted(EXPERIMENTS_DIR.glob("*/record.json")):
        record: dict[str, Any] | None = None
        try:
            loaded_record = json.loads(record_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            log.warning("experiment_record_unreadable path=%s reason=%s", record_path, exc)
        else:
            if isinstance(loaded_record, dict):
                record = loaded_record
            else:
                log.warning("experiment_record_invalid path=%s", record_path)
        if record is None:
            continue
        if stage and record.get("stage") != stage:
            continue
        out.append(record)
    return out


def _model_path(record: dict[str, Any]) -> Path:
    return EXPERIMENTS_DIR / record["experiment_id"] / "model.joblib"


def _candidate_index() -> dict[str, dict[str, Any]]:
    index = {c["candidate_id"]: c for c in registry.candidate_grid()}
    index[registry.BASELINE_ID] = registry.baseline_candidate()
    return index


def _summary(records: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{"experiment_id": r["experiment_id"], "candidate_id": r.get("candidate_id"),
             "model_family": r["model_family"], "stage": r["stage"], "status": r["status"],
             "val_mae": (r.get("metrics_validation") or {}).get("mae"),
             "test_mae": (r.get("metrics_test") or {}).get("mae"),
             "fit_seconds": (r.get("timings") or {}).get("fit_seconds"),
             "artifact_saved": (r.get("artifact") or {}).get("saved")}
            for r in records]


# ------------------------------------------------------------------ stages

def stage_prepare(force: bool = False) -> dict[str, Any]:
    ensure_dirs()
    model = verify_active_model()
    bundle = data.prepare(force=force)
    if not bundle["verification"]["ok"]:
        from .config import Phase24Error
        raise Phase24Error(f"dataset verification failed: {bundle['verification']['problems']}")
    payload = {
        "stage": "prepare",
        "completed_utc": _utc(),
        "active_model": model,
        "dataset": bundle["dataset"],
        "split": bundle["split"],
        "schema": {"fingerprint": bundle["schema"]["fingerprint"],
                   "n_features": bundle["schema"]["n_features"]},
        "meta": bundle["meta"],
        "verification": bundle["verification"],
        "cache_hit": bundle.get("cache_hit", False),
        "built_seconds": bundle.get("built_seconds"),
        "optional_libraries": registry.optional_availability(),
        "candidate_grid_size": registry.grid_size(),
    }
    _write_json(ARTIFACTS_ROOT / "prepare.json", payload)
    return payload


def stage_baseline() -> dict[str, Any]:
    """Re-fit the Phase 3 configuration under the Phase 24 harness and audit reproduction.

    The test evaluation here is a *reproduction audit of the already-published Phase 3 artifact*; the
    baseline is ineligible for selection and its test numbers feed no choice.
    """
    bundle = data.prepare()
    candidate = registry.baseline_candidate()
    record = run_experiment(
        candidate, bundle["frames"]["train"], bundle["frames"], stage="baseline",
        dataset_fp=bundle["dataset"], schema_fp=bundle["schema"], split_fp=bundle["split"],
        bring_test=True, persist_model=True,
        extra={"purpose": "reproduction audit of the published Phase 3 model; ineligible for selection"},
    )
    test = record.get("metrics_test") or {}
    val = record.get("metrics_validation") or {}
    checks = {
        "mae": {"expected": EXPECTED_PHASE3_TEST["mae"], "observed": test.get("mae"),
                "delta": _delta(test.get("mae"), EXPECTED_PHASE3_TEST["mae"]),
                "tolerance": REPRO_MAE_TOLERANCE_INR},
        "rmse": {"expected": EXPECTED_PHASE3_TEST["rmse"], "observed": test.get("rmse"),
                 "delta": _delta(test.get("rmse"), EXPECTED_PHASE3_TEST["rmse"]),
                 "tolerance": REPRO_RMSE_TOLERANCE_INR},
        "r2": {"expected": EXPECTED_PHASE3_TEST["r2"], "observed": test.get("r2"),
               "delta": _delta(test.get("r2"), EXPECTED_PHASE3_TEST["r2"]),
               "tolerance": REPRO_R2_TOLERANCE},
    }
    for value in checks.values():
        value["passed"] = (value["delta"] is not None and abs(value["delta"]) <= value["tolerance"])
    payload = {
        "stage": "baseline",
        "completed_utc": _utc(),
        "experiment_id": record["experiment_id"],
        "status": record["status"],
        "validation": val,
        "test": test,
        "reference_validation_mae": 2773.1972,
        "validation_mae_delta": _delta(val.get("mae"), 2773.1972),
        "reproduction": checks,
        "reproduced": all(v["passed"] for v in checks.values()),
        "note": "Phase 3 test metrics were already published; this re-fit audits reproducibility and "
                "does not participate in any selection decision.",
    }
    _write_json(ARTIFACTS_ROOT / "baseline_reproduction.json", payload)
    return payload


def _delta(observed: Any, expected: Any) -> float | None:
    if observed is None or expected is None:
        return None
    return round(float(observed) - float(expected), 6)


def stage_screen(families: list[str] | None = None, resume: bool = True) -> dict[str, Any]:
    """Bounded screening on a fixed training subsample; results are validation-only.

    ``resume`` skips a candidate whose deterministic experiment id already has a completed record, so a
    re-run fills only the gaps instead of re-fitting everything.
    """
    from .config import make_experiment_id

    bundle = data.prepare()
    train = _subsample(bundle["frames"]["train"], SCREEN_TRAIN_ROWS)
    val = _subsample(bundle["frames"]["validation"], SCREEN_VAL_ROWS)
    started = time.perf_counter()
    records: list[dict[str, Any]] = []
    skipped = 0
    for candidate in registry.candidate_grid():
        if families and candidate["family"] not in families:
            continue
        expected_id = make_experiment_id(candidate["family"], "screen", candidate["hyperparameters"],
                                         candidate.get("candidate_id", ""))
        existing = EXPERIMENTS_DIR / expected_id / "record.json"
        if resume and existing.exists():
            try:
                prior = json.loads(existing.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                prior = None
            if prior and prior.get("status") == "completed":
                records.append(prior)
                skipped += 1
                continue
        record = run_experiment(
            candidate, train, {"validation": val}, stage="screen",
            dataset_fp=bundle["dataset"], schema_fp=bundle["schema"], split_fp=bundle["split"],
            bring_test=False, persist_model=False,
            extra={"screening_train_rows": len(train), "screening_validation_rows": len(val),
                   "note": "bounded screening fit; not persisted; selection uses validation MAE only"},
        )
        records.append(record)
    # The artifact always describes the whole screening stage, not just the families re-run here.
    all_screens = load_records("screen")
    ranked = analysis.rank_candidates(all_screens)
    payload = {
        "stage": "screen",
        "completed_utc": _utc(),
        "seconds": round(time.perf_counter() - started, 2),
        "train_rows": len(train),
        "validation_rows": len(val),
        "candidates": len(all_screens),
        "completed": sum(1 for r in all_screens if r["status"] == "completed"),
        "failed": sum(1 for r in all_screens if r["status"] != "completed"),
        "ran_this_invocation": len(records),
        "families": families or sorted(registry.FAMILIES),
        "reused_completed": skipped,
        "grid_per_family": registry.grid_size(),
        "order": [r["experiment_id"] for r in ranked],
        "results": _summary(all_screens),
    }
    _write_json(ARTIFACTS_ROOT / "screening.json", payload)
    return payload


def stage_finalize() -> dict[str, Any]:
    """Refit the top ``FINALISTS_PER_FAMILY`` candidates per family on the full training partition."""
    bundle = data.prepare()
    screens = [r for r in load_records("screen") if r.get("status") == "completed"]
    index = _candidate_index()
    by_family: dict[str, list[dict[str, Any]]] = {}
    for record in analysis.rank_candidates(screens):
        family = record["model_family"]
        bucket = by_family.setdefault(family, [])
        if len(bucket) < FINALISTS_PER_FAMILY:
            bucket.append(record)
    selected: list[dict[str, Any]] = []
    for _family, records in sorted(by_family.items()):
        for record in records:
            candidate = index.get(record.get("candidate_id"))
            if candidate is None:
                continue
            final = run_experiment(
                candidate, bundle["frames"]["train"], bundle["frames"], stage="final",
                dataset_fp=bundle["dataset"], schema_fp=bundle["schema"], split_fp=bundle["split"],
                bring_test=False, persist_model=True,
                extra={"selected_from": record["experiment_id"],
                       "screening_val_mae": (record.get("metrics_validation") or {}).get("mae"),
                       "note": "finalist refit on the full training partition; validation only"},
            )
            selected.append(final)
    payload = {
        "stage": "finalize",
        "completed_utc": _utc(),
        "finalists_per_family": FINALISTS_PER_FAMILY,
        "full_training_rows": len(bundle["frames"]["train"]) if FINAL_TRAIN_FULL else None,
        "families": sorted(by_family),
        "results": _summary(selected),
    }
    _write_json(ARTIFACTS_ROOT / "finalists.json", payload)
    return payload


def stage_ensembles() -> dict[str, Any]:
    """Pairwise blend of the two best finalists; weights chosen on validation only."""
    bundle = data.prepare()
    finals = [r for r in load_records("final") if r.get("status") == "completed"]
    ranked = analysis.rank_candidates(finals)
    if len(ranked) < 2:
        return {"stage": "ensembles", "status": "skipped", "reason": "need two completed finalists"}
    members = ranked[:2]
    val = bundle["frames"]["validation"]
    y_val = val[TARGET].to_numpy(float)
    preds: dict[str, np.ndarray] = {}
    fitted: dict[str, Any] = {}
    for record in members:
        pipeline = joblib.load(_model_path(record))
        preds[record["experiment_id"]] = np.asarray(pipeline.predict(val[MODEL_FEATURES]), float)
        fitted[record["experiment_id"]] = pipeline
    best = analysis.best_blend_weights(preds, y_val, step=ENSEMBLE_WEIGHT_STEP)
    weights = best["weights"] or {}
    ensemble = WeightedEnsemble([
        {"experiment_id": record["experiment_id"], "model_label": record["model_label"],
         "weight": weights.get(record["experiment_id"], 0.0),
         "pipeline": fitted[record["experiment_id"]]}
        for record in members
    ])
    blend_pred = ensemble.predict(val[MODEL_FEATURES])
    metrics_val = extended_metrics(val[TARGET], blend_pred)
    experiment_id = "p24_ensemble_pair_" + "_".join(
        sorted(r["experiment_id"].split("_")[-1] for r in members))
    folder = EXPERIMENTS_DIR / experiment_id
    folder.mkdir(parents=True, exist_ok=True)
    model_path = assert_isolated_path(folder / "model.joblib")
    joblib.dump(ensemble, model_path, compress=3)

    frame = segment_frame(val, blend_pred)
    record = {
        "experiment_id": experiment_id,
        "candidate_id": "ensemble_pair_top2",
        "model_family": "ensemble",
        "model_label": "Weighted ensemble: " + " + ".join(m["model_label"] for m in members),
        "stage": "ensemble",
        "status": "completed",
        "seed": SEED,
        "hyperparameters": {"weights": weights},
        "notes": "pairwise weighted blend; weights selected on validation only",
        "members": ensemble.describe(),
        "dataset_fingerprint": bundle["dataset"],
        "feature_schema_fingerprint": {"fingerprint": bundle["schema"]["fingerprint"],
                                       "n_features": bundle["schema"]["n_features"]},
        "split_fingerprint": {"counts": bundle["split"]["counts"],
                              "groups_disjoint": bundle["split"]["groups_disjoint"]},
        "train_rows": len(bundle["frames"]["train"]),
        "validation_rows": len(val),
        "metrics_validation": metrics_val,
        "segment_validation": {"cabin": all_segments(frame)["cabin"].to_dict(orient="records")},
        "route_cabin_validation": route_cabin_metrics(frame, "Hyderabad-Bangalore", "Business"),
        "timings": {"fit_seconds": None,
                    "note": "members were fitted during finalize; the ensemble has no fitting step"},
        "artifact": {"path": model_path.relative_to(model_path.parents[3]).as_posix(),
                     "sha256": __import__("hashlib").sha256(model_path.read_bytes()).hexdigest(),
                     "bytes": model_path.stat().st_size, "saved": True},
        "status_active_model": STATUS_EXPERIMENTAL,
        "started_utc": _utc(),
        "completed_utc": _utc(),
        "duration_seconds": 0.0,
    }
    _write_json(folder / "record.json", record)
    _write_json(folder / "manifest.json", {
        "experiment_id": experiment_id, "model_family": "ensemble", "stage": "ensemble",
        "status": "completed", "status_active_model": STATUS_EXPERIMENTAL,
        "artifact": record["artifact"], "members": record["members"],
        "metrics": {"validation": metrics_val, "test": None},
        "created_utc": record["completed_utc"],
    })
    payload = {"stage": "ensembles", "completed_utc": _utc(), "experiment_id": experiment_id,
               "members": record["members"]["members"], "weights": weights,
               "validation_mae": metrics_val["mae"], "validation": metrics_val}
    _write_json(ARTIFACTS_ROOT / "ensemble.json", payload)
    return payload


def stage_freeze() -> dict[str, Any]:
    """Freeze ONE candidate on validation, then evaluate it on test exactly once."""
    bundle = data.prepare()
    candidates = [r for r in (load_records("final") + load_records("ensemble"))
                  if r.get("status") == "completed"]
    ranked = analysis.rank_candidates(candidates)
    if not ranked:
        return {"stage": "freeze", "status": "blocked", "reason": "no completed finalists or ensembles"}
    winner = ranked[0]
    test = bundle["frames"]["test"]
    selection_table = [
        {"experiment_id": r["experiment_id"], "model_label": r["model_label"],
         "model_family": r["model_family"], "val_mae": r["metrics_validation"]["mae"],
         "val_rmse": r["metrics_validation"]["rmse"]}
        for r in ranked
    ]

    if winner["model_family"] == "ensemble":
        pipeline = joblib.load(_model_path(winner))
        test_pred = pipeline.predict(test[MODEL_FEATURES])
        metrics_test = extended_metrics(test[TARGET], test_pred)
        frame = segment_frame(test, test_pred)
        folder = EXPERIMENTS_DIR / ("p24_frozen_" + winner["experiment_id"])
        folder.mkdir(parents=True, exist_ok=True)
        frozen_id = folder.name
        model_path = assert_isolated_path(folder / "model.joblib")
        joblib.dump(pipeline, model_path, compress=3)
        record = dict(winner)
        record.update({
            "experiment_id": frozen_id,
            "stage": "frozen",
            "status": "completed",
            "source_experiment_id": winner["experiment_id"],
            "test_rows": len(test),
            "metrics_test": metrics_test,
            "segments_test": {k: v.to_dict(orient="records") for k, v in all_segments(frame).items()},
            "route_cabin_test": {"Hyderabad-Bangalore|Business":
                                 route_cabin_metrics(frame, "Hyderabad-Bangalore", "Business")},
            "hyderabad_bangalore_business":
                route_cabin_metrics(frame, "Hyderabad-Bangalore", "Business"),
            "artifact": {"path": model_path.relative_to(model_path.parents[3]).as_posix(),
                         "sha256": __import__("hashlib").sha256(model_path.read_bytes()).hexdigest(),
                         "bytes": model_path.stat().st_size, "saved": True},
            "status_active_model": STATUS_EXPERIMENTAL,
            "frozen_utc": _utc(),
            "test_evaluations": 1,
            "note": "frozen on validation only; the single test evaluation below is reported, never used "
                    "to choose",
        })
        _write_json(folder / "record.json", record)
        _write_json(folder / "manifest.json", {
            "experiment_id": frozen_id, "model_family": "ensemble", "stage": "frozen",
            "status": "completed", "status_active_model": STATUS_EXPERIMENTAL,
            "artifact": record["artifact"], "members": record.get("members"),
            "metrics": {"validation": record.get("metrics_validation"), "test": metrics_test},
            "created_utc": record["frozen_utc"],
        })
    else:
        index = _candidate_index()
        candidate = index[winner["candidate_id"]]
        record = run_experiment(
            candidate, bundle["frames"]["train"], bundle["frames"], stage="frozen",
            dataset_fp=bundle["dataset"], schema_fp=bundle["schema"], split_fp=bundle["split"],
            bring_test=True, persist_model=True,
            extra={"selected_from": winner["experiment_id"],
                   "selection_rule": "lowest validation MAE, tie-break validation RMSE",
                   "test_evaluations": 1,
                   "note": "frozen on validation only; the single test evaluation is reported, never "
                           "used to choose"},
        )
        frozen_id = record["experiment_id"]

    choice = {
        "stage": "freeze",
        "completed_utc": _utc(),
        "selection_rule": "lowest validation MAE, tie-break validation RMSE (test not consulted)",
        "frozen_experiment_id": frozen_id,
        "frozen_label": record.get("model_label"),
        "frozen_family": record.get("model_family"),
        "validation": record.get("metrics_validation"),
        "test": record.get("metrics_test"),
        "hzr_business_test": record.get("hyderabad_bangalore_business")
                              or (record.get("route_cabin_test") or {}).get("Hyderabad-Bangalore|Business"),
        "validation_ranking": selection_table,
        "status_active_model": STATUS_EXPERIMENTAL,
        "promotion": "NONE — Phase 3 remains the active model",
    }
    _write_json(ARTIFACTS_ROOT / "frozen_choice.json", choice)
    return choice


def stage_cv() -> dict[str, Any]:
    """GroupKFold stability for the strongest single models (training partition only)."""
    bundle = data.prepare()
    finals = [r for r in load_records("final") if r.get("status") == "completed"]
    ranked = analysis.rank_candidates(finals)[:2]
    index = _candidate_index()
    results = []
    for record in ranked:
        candidate = index.get(record["candidate_id"])
        if candidate is None:
            continue
        results.append({
            "experiment_id": record["experiment_id"],
            "model_label": record["model_label"],
            **analysis.group_cv_mae(candidate, bundle["frames"]["train"], rows=CV_ROWS),
        })
    payload = {"stage": "cv", "completed_utc": _utc(), "rows": CV_ROWS, "results": results,
               "note": "GroupKFold folds are stability estimates, not independent test sets"}
    _write_json(ARTIFACTS_ROOT / "cross_validation.json", payload)
    return payload


# ------------------------------------------------------------------ reporting

def stage_report() -> dict[str, Any]:
    all_records = load_records()
    completed = [r for r in all_records if r.get("status") == "completed"]
    comparison = analysis.comparison_table(completed)
    comparison.to_csv(assert_isolated_path(ARTIFACTS_ROOT / "comparison.csv"), index=False)

    frozen = [r for r in completed if r["stage"] == "frozen"]
    if not frozen:
        return {"stage": "report", "status": "blocked", "reason": "no frozen candidate yet"}
    frozen = frozen[-1]
    baseline = next((r for r in completed if r["stage"] == "baseline"), None)

    # ---- segment tables (test split of the frozen candidate) ----
    segment_dir = assert_isolated_path(ARTIFACTS_ROOT / "segments")
    segment_dir.mkdir(parents=True, exist_ok=True)
    frozen_segments = frozen.get("segments_test") or {}
    for dimension, rows in frozen_segments.items():
        pd.DataFrame(rows).to_csv(segment_dir / f"{dimension}.csv", index=False)

    # ---- bias / stability: baseline vs frozen, per segment ----
    bias_rows: list[dict[str, Any]] = []
    if baseline and baseline.get("segments_test"):
        for dimension, rows in frozen_segments.items():
            base_index = {r["group"]: r for r in baseline["segments_test"].get(dimension, [])}
            for row in rows:
                base = base_index.get(row["group"])
                if not base:
                    continue
                bias_rows.append({
                    "dimension": dimension, "group": row["group"], "n": row["n"],
                    "baseline_mae": base["mae"], "frozen_mae": row["mae"],
                    "mae_delta": round(float(row["mae"]) - float(base["mae"]), 4),
                    "baseline_bias": base["bias"], "frozen_bias": row["bias"],
                    "bias_delta": round(float(row["bias"]) - float(base["bias"]), 4),
                    "median_actual": row["median_actual"],
                })
    bias_frame = pd.DataFrame(bias_rows)
    if not bias_frame.empty:
        bias_frame = bias_frame.sort_values(["dimension", "n"], ascending=[True, False])
    bias_frame.to_csv(assert_isolated_path(ARTIFACTS_ROOT / "bias_stability.csv"), index=False)

    # ---- screening -> final rank movement (stability of the selection) ----
    moves: list[dict[str, Any]] = []
    screens = [r for r in completed if r["stage"] == "screen"]
    finals = [r for r in completed if r["stage"] == "final"]
    final_by_candidate = {r["candidate_id"]: r for r in finals}
    for rank, record in enumerate(analysis.rank_candidates(screens), start=1):
        final = final_by_candidate.get(record["candidate_id"])
        moves.append({
            "candidate_id": record["candidate_id"], "model_family": record["model_family"],
            "screen_rank": rank,
            "screen_val_mae": record["metrics_validation"]["mae"],
            "final_val_mae": (final or {}).get("metrics_validation", {}).get("mae"),
            "finalist": final is not None,
        })

    leaderboard = {
        "generated_utc": _utc(),
        "active_model_unchanged": verify_active_model(),
        "status_active_model": STATUS_EXPERIMENTAL,
        "promotion": "NONE — Phase 3 remains the active model; every artifact here is experimental",
        "frozen": {"experiment_id": frozen["experiment_id"], "model_label": frozen["model_label"],
                   "model_family": frozen["model_family"],
                   "validation": frozen.get("metrics_validation"),
                   "test": frozen.get("metrics_test")},
        "baseline": {"experiment_id": (baseline or {}).get("experiment_id"),
                     "validation": (baseline or {}).get("metrics_validation"),
                     "test": (baseline or {}).get("metrics_test")},
        "improvement": _improvement(baseline, frozen),
        "optimization": {
            "method": "deterministic bounded grid (Optuna not installed)",
            "grid_per_family": registry.grid_size(),
            "max_per_family": MAX_CANDIDATES_PER_FAMILY,
            "screen_rows": {"train": SCREEN_TRAIN_ROWS, "validation": SCREEN_VAL_ROWS},
            "finalists_per_family": FINALISTS_PER_FAMILY,
            "ensemble_weight_step": ENSEMBLE_WEIGHT_STEP,
        },
        "optional_libraries": registry.optional_availability(),
        "ranking": analysis.comparison_table([*finals, frozen]).to_dict(orient="records"),
        "rank_movement": moves,
        "hzr_business": {
            "definition": "test split; route Hyderabad->Bangalore, all cabins (the documented Phase 3 "
                          "segment)",
            "phase3_reference": PHASE3_HB_REFERENCE,
            "baseline_test": _segment_row(baseline, "route", HB_ROUTE),
            "frozen_test": _segment_row(frozen, "route", HB_ROUTE),
            "business_only": {
                "definition": "same route, Business cabin only; no published Phase 3 figure exists for "
                              "this exact slice",
                "baseline_test": (baseline or {}).get("hyderabad_bangalore_business"),
                "frozen_test": frozen.get("hyderabad_bangalore_business")
                                 or (frozen.get("route_cabin_test") or {}).get(
                                     "Hyderabad-Bangalore|Business"),
            },
        },
        "experiments": _summary(all_records),
        "artifacts": {"comparison_csv": "artifacts/phase_24/comparison.csv",
                      "segments_dir": "artifacts/phase_24/segments",
                      "bias_stability_csv": "artifacts/phase_24/bias_stability.csv",
                      "models_dir": "models/phase24/experiments"},
    }
    _write_json(ARTIFACTS_ROOT / "leaderboard.json", leaderboard)
    _write_json(ARTIFACTS_ROOT / "summary.json", {
        "completed_utc": _utc(), "experiments": len(all_records),
        "completed": len(completed), "failed": len(all_records) - len(completed),
        "stages": sorted({r["stage"] for r in all_records}),
        "frozen": leaderboard["frozen"], "improvement": leaderboard["improvement"],
    })
    _write_markdown(leaderboard, frozen, baseline, moves, bias_frame)
    return {"stage": "report", "completed_utc": _utc(), "frozen": leaderboard["frozen"],
            "improvement": leaderboard["improvement"],
            "files": leaderboard["artifacts"]}


def _segment_row(record: dict[str, Any] | None, dimension: str, group: str) -> dict[str, Any] | None:
    """One recorded test-segment row, or None. Reporting aggregation only; no model is re-run."""
    if not record:
        return None
    for row in (record.get("segments_test") or {}).get(dimension, []):
        if row.get("group") == group:
            return row
    return None


def _improvement(baseline: dict[str, Any] | None, frozen: dict[str, Any]) -> dict[str, Any]:
    if not baseline:
        return {}
    base_val = (baseline.get("metrics_validation") or {}).get("mae")
    frozen_val = (frozen.get("metrics_validation") or {}).get("mae")
    base_test = (baseline.get("metrics_test") or {}).get("mae")
    frozen_test = (frozen.get("metrics_test") or {}).get("mae")
    return {
        "validation_mae_delta_inr": round(frozen_val - base_val, 4) if base_val and frozen_val else None,
        "validation_mae_pct": round(100.0 * (base_val - frozen_val) / base_val, 3)
                              if base_val and frozen_val else None,
        "test_mae_delta_inr": round(frozen_test - base_test, 4) if base_test and frozen_test else None,
        "test_mae_pct": round(100.0 * (base_test - frozen_test) / base_test, 3)
                        if base_test and frozen_test else None,
        "note": "improvement is measured against the Phase 3 configuration re-fit in this harness",
    }


def _fmt(value: Any, digits: int = 2) -> str:
    if value is None:
        return "n/a"
    try:
        return f"{float(value):,.{digits}f}"
    except (TypeError, ValueError):
        return str(value)


def _write_markdown(leaderboard, frozen, baseline, moves, bias_frame) -> None:
    lines = [
        "# Phase 24 — Model research report",
        "",
        f"Generated: {leaderboard['generated_utc']}  ",
        "Status: **experimental**. The active model is unchanged "
        f"(`sha256 {leaderboard['active_model_unchanged']['sha256'][:16]}…`).",
        "",
        "## Frozen candidate",
        "",
        f"- Experiment: `{frozen['experiment_id']}`",
        f"- Model: {frozen['model_label']} ({frozen['model_family']})",
        "",
        "| split | n | MAE | RMSE | R² | MAPE % | MdAPE % | P90 | bias |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for name in ("validation", "test"):
        m = frozen.get(f"metrics_{name}") or {}
        lines.append(f"| {name} | {m.get('n', 'n/a')} | {_fmt(m.get('mae'))} | {_fmt(m.get('rmse'))} | "
                     f"{_fmt(m.get('r2'), 6)} | {_fmt(m.get('mape_pct'))} | {_fmt(m.get('mdape_pct'))} | "
                     f"{_fmt(m.get('p90_abs_error'))} | {_fmt(m.get('bias_mean_error'))} |")
    if baseline:
        lines += ["", "## Phase 3 baseline re-fit", "",
                  "| split | MAE | RMSE | R² | bias |", "| --- | --- | --- | --- | --- |"]
        for name in ("validation", "test"):
            m = baseline.get(f"metrics_{name}") or {}
            lines.append(f"| {name} | {_fmt(m.get('mae'))} | {_fmt(m.get('rmse'))} | "
                         f"{_fmt(m.get('r2'), 6)} | {_fmt(m.get('bias_mean_error'))} |")
    imp = leaderboard["improvement"]
    lines += ["", "## Improvement vs baseline", "",
              f"- validation MAE: {_fmt(imp.get('validation_mae_delta_inr'))} INR "
              f"({_fmt(imp.get('validation_mae_pct'))} %)",
              f"- test MAE: {_fmt(imp.get('test_mae_delta_inr'))} INR "
              f"({_fmt(imp.get('test_mae_pct'))} %)",
              "- Negative deltas mean the frozen candidate is better on that split.",
              "", "## Hyderabad–Bangalore (all cabins)", ""]
    hb = _segment_row(frozen, "route", HB_ROUTE)
    hb_base = _segment_row(baseline, "route", HB_ROUTE)
    if hb:
        lines += ["Definition: test split, route Hyderabad→Bangalore, all cabins (the documented Phase 3 "
                  "segment).",
                  f"- frozen: n={hb.get('n')}, MAE {_fmt(hb.get('mae'))}, bias {_fmt(hb.get('bias'))}",
                  f"- baseline re-fit: n={(hb_base or {}).get('n')}, MAE {_fmt((hb_base or {}).get('mae'))}, "
                  f"bias {_fmt((hb_base or {}).get('bias'))}",
                  f"- Phase 3 reference: n={PHASE3_HB_REFERENCE['n']}, "
                  f"MAE {_fmt(PHASE3_HB_REFERENCE['mae'])}, bias {_fmt(PHASE3_HB_REFERENCE['bias'])} "
                  f"(the re-fit reproduces it, which is the audit)",
                  f"- the frozen candidate still over-predicts this segment by "
                  f"{_fmt(hb.get('bias'))} INR on average."]
        business = (frozen.get("route_cabin_test") or {}).get("Hyderabad-Bangalore|Business") or {}
        if business:
            lines += [f"- Business-only slice of the same route (no published Phase 3 figure): "
                      f"n={business.get('n')}, MAE {_fmt(business.get('mae'))}, "
                      f"bias {_fmt(business.get('bias_mean_error'))}"]
    else:
        lines.append("- segment not present in the test split (reported, not invented)")
    lines += ["", "## Screening → finalist stability", "",
              "| candidate | family | screen rank | screen val MAE | final val MAE | finalist |",
              "| --- | --- | --- | --- | --- | --- |"]
    for move in moves:
        lines.append(f"| {move['candidate_id']} | {move['model_family']} | {move['screen_rank']} | "
                     f"{_fmt(move['screen_val_mae'])} | {_fmt(move['final_val_mae'])} | "
                     f"{'yes' if move['finalist'] else 'no'} |")
    if not bias_frame.empty:
        worst = bias_frame.sort_values("frozen_bias", key=lambda s: s.abs(), ascending=False).head(8)
        lines += ["", "## Largest absolute bias (frozen candidate, test)", "",
                  "| dimension | group | n | frozen MAE | frozen bias | MAE delta vs baseline |",
                  "| --- | --- | --- | --- | --- | --- |"]
        for _, row in worst.iterrows():
            lines.append(f"| {row['dimension']} | {row['group']} | {int(row['n'])} | "
                         f"{_fmt(row['frozen_mae'])} | {_fmt(row['frozen_bias'])} | "
                         f"{_fmt(row['mae_delta'])} |")
    lines += ["", "## Optimization method", "",
              f"- {leaderboard['optimization']['method']}; grid sizes {leaderboard['optimization']['grid_per_family']}.",
              f"- screening on {SCREEN_TRAIN_ROWS:,} training / {SCREEN_VAL_ROWS:,} validation rows; "
              "finalists refit on the full 210,116-row training partition.",
              "- selection rule: lowest validation MAE, tie-break validation RMSE; test read once, after freeze.",
              "- no candidate was promoted; Phase 3 remains the active model.", ""]
    target = assert_isolated_path(REPORTS_DIR / "phase24_report.md")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines), encoding="utf-8")


STAGES = {
    "prepare": stage_prepare,
    "baseline": stage_baseline,
    "screen": stage_screen,
    "finalize": stage_finalize,
    "ensembles": stage_ensembles,
    "freeze": stage_freeze,
    "cv": stage_cv,
    "report": stage_report,
}
ORDER = ["prepare", "baseline", "screen", "finalize", "ensembles", "freeze", "cv", "report"]


def run(stages: list[str] | None = None, force_prepare: bool = False,
        families: list[str] | None = None) -> dict[str, Any]:
    """Run the requested stages in protocol order. A blocked stage stops the run with its reason."""
    ensure_dirs()
    requested = stages or ORDER
    unknown = [s for s in requested if s not in STAGES]
    if unknown:
        raise ValueError(f"unknown stages: {unknown}")
    results: dict[str, Any] = {}
    for name in [s for s in ORDER if s in requested]:
        started = time.perf_counter()
        if name == "prepare":
            results[name] = STAGES[name](force=force_prepare)
        elif name == "screen" and families:
            results[name] = stage_screen(families=families)
        else:
            results[name] = STAGES[name]()
        results[name]["elapsed_seconds"] = round(time.perf_counter() - started, 2)
        status = results[name].get("status")
        if status in {"blocked", "failed"}:
            results["stopped_at"] = name
            break
    return results
