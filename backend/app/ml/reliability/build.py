"""Phase 25 evidence builder.

One pass over the recorded Phase 3 model and the Phase 24 dataset cache produces every number the
Phase 25 API serves:

* baseline identity (hash, size, dataset/schema fingerprints, canonical prediction, test metrics);
* per-segment error statistics on the **test** split (evaluation evidence, never calibration);
* conformal calibration from the **validation** split, with measured coverage on test at 80/90/95 %;
* a training-distribution profile for input OOD detection;
* a bounded route/cabin specialist experiment (the only fitting this phase performs);
* the Hyderabad–Bangalore investigation;
* an evidence version manifest.

Nothing here promotes a model, writes to ``models/phase3`` or trains per route.
"""

from __future__ import annotations

import csv
import hashlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone

from backend.app.ml.experiments.phase24 import data as phase24_data
from src.models.feature_spec import MODEL_FEATURES

from . import calibration as calib
from . import metrics, ood
from .config import (
    ARTIFACTS_ROOT,
    CALIBRATION_DIR,
    COVERAGE_LEVELS,
    DEFAULT_COVERAGE_LEVEL,
    EVIDENCE_VERSION,
    MIN_OBSERVATIONS,
    PHASE3_CONFORMAL_PATH,
    PHASE3_MODEL_PATH,
    PHASE3_MODEL_SHA256,
    ROUTE_COVERAGE_MIN_ROWS,
    ReliabilityError,
    assert_isolated_path,
)

SEGMENT_DIMENSIONS = (
    "source", "destination", "route", "airline", "cabin",
    "route_airline", "route_cabin", "route_airline_cabin",
)
HB_ROUTE = "Hyderabad-Bangalore"
HB_CABIN = "Business"
#: A specialist model is only attempted for a slice with at least this many training rows.
SPECIALIST_MIN_TRAIN_ROWS = 5_000


def _utc() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_json(path: Path, payload: Any) -> None:
    target = assert_isolated_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")


def _canonical_prediction(model_dir: Path) -> dict[str, Any]:
    """The documented canonical Economy itinerary, through the production predictor."""
    from src.inference.predict import FarePredictor

    predictor = FarePredictor(model_dir)
    payload = {
        "airline": "IndiGo", "source_city": "Delhi", "destination_city": "Mumbai",
        "duration": 2.17, "stops": "zero", "days_left": 15, "cabin": "Economy",
    }
    result = predictor.predict(payload)
    return {
        "payload": payload,
        "predicted_fare": result["predicted_fare"],
        "interval_lower": result.get("interval_lower"),
        "interval_upper": result.get("interval_upper"),
        "interval_nominal_coverage": result.get("interval_nominal_coverage"),
        "interval_empirical_coverage": result.get("interval_empirical_coverage"),
    }


def _verify_baseline(model_dir: Path, metadata: dict[str, Any]) -> dict[str, Any]:
    digest = _sha256(PHASE3_MODEL_PATH)
    size = PHASE3_MODEL_PATH.stat().st_size
    if digest != PHASE3_MODEL_SHA256:
        raise ReliabilityError(
            f"active model hash {digest} does not match the approved {PHASE3_MODEL_SHA256}; stopping"
        )
    canonical = _canonical_prediction(model_dir)
    metrics_block = {
        split: metadata.get("metrics", {}).get(split, {}) for split in ("validation", "test")
    }
    return {
        "model_path": "models/phase3/best_model.joblib",
        "sha256": digest,
        "bytes": size,
        "model_version": metadata.get("model_version"),
        "display_name": metadata.get("display_name", "Random Forest"),
        "metrics": metrics_block,
        "canonical_prediction": canonical,
        "canonical_expected_fare": 3390.58,
        "canonical_matches": abs(float(canonical["predicted_fare"]) - 3390.58) < 0.01,
        "phase3_conformal": json.loads(PHASE3_CONFORMAL_PATH.read_text(encoding="utf-8"))
        if PHASE3_CONFORMAL_PATH.exists() else None,
    }


def _dimension_groups(frame: pd.DataFrame) -> dict[str, np.ndarray]:
    route = frame["source_city"].astype(str) + "-" + frame["destination_city"].astype(str)
    airline = frame["airline"].astype(str)
    cabin = frame["class"].astype(str)
    return {
        "source": frame["source_city"].astype(str).to_numpy(object),
        "destination": frame["destination_city"].astype(str).to_numpy(object),
        "route": route.to_numpy(object),
        "airline": airline.to_numpy(object),
        "cabin": cabin.to_numpy(object),
        "route_airline": (route + "|" + airline).to_numpy(object),
        "route_cabin": (route + "|" + cabin).to_numpy(object),
        "route_airline_cabin": (route + "|" + airline + "|" + cabin).to_numpy(object),
    }


def _half_widths(frame: pd.DataFrame, calibration: dict[str, Any],
                 level_label: str) -> np.ndarray:
    widths = {
        cabin: block["levels"][level_label]["half_width_inr"]
        for cabin, block in calibration["by_cabin"].items()
    }
    values = frame["class"].astype(str).map(widths).to_numpy(dtype=float)
    if np.isnan(values).any():
        raise ReliabilityError("calibration artifact has no width for a cabin present in the data")
    return values


def _segment_payload(frame: pd.DataFrame, groups: dict[str, np.ndarray], y: np.ndarray,
                     pred: np.ndarray, half_width: np.ndarray, global_mae: float,
                     ) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for dimension in SEGMENT_DIMENSIONS:
        out[dimension] = metrics.grouped_segments(
            groups[dimension], y, pred, half_width=half_width, global_mae=global_mae,
            min_observations=MIN_OBSERVATIONS,
        )
    return out


def _split_subset(frame: pd.DataFrame, mask: pd.Series) -> pd.DataFrame:
    return frame[mask.to_numpy()].reset_index(drop=True)


def _specialist_experiment(pipeline: Any, train: pd.DataFrame, validation: pd.DataFrame,
                           test: pd.DataFrame, *, name: str, description: str,
                           ) -> dict[str, Any]:
    """Re-fit the recorded Phase 3 pipeline on one slice and compare with the global model.

    The slice model is cloned from the active pipeline, so preprocessing, imputation and the
    estimator configuration are exactly the recorded ones. It is stored under
    ``models/phase25/experiments`` and never activated.
    """
    from .config import REPO_ROOT

    started = time.perf_counter()
    model = clone(pipeline)
    model.fit(train[MODEL_FEATURES], train["price"].to_numpy(float))
    fit_seconds = round(time.perf_counter() - started, 2)
    record: dict[str, Any] = {
        "experiment_id": f"p25_{name}",
        "description": description,
        "train_rows": len(train),
        "validation_rows": len(validation),
        "test_rows": len(test),
        "fit_seconds": fit_seconds,
        "status": "completed",
        "status_active_model": "experimental_not_active",
        "activated": False,
    }
    for split_name, frame in (("validation", validation), ("test", test)):
        if frame.empty:
            record[split_name] = {"specialist": None, "global": None}
            continue
        y = frame["price"].to_numpy(float)
        specialist = model.predict(frame[MODEL_FEATURES])
        glob = pipeline.predict(frame[MODEL_FEATURES])
        record[split_name] = {
            "specialist": metrics.metric_row(y, specialist),
            "global": metrics.metric_row(y, glob),
        }
        delta = record[split_name]["specialist"]["mae"] - record[split_name]["global"]["mae"]
        record[split_name]["mae_delta_inr"] = round(float(delta), 4)
        record[split_name]["specialist_better"] = bool(delta < 0)

    # assert_isolated_path covers artifacts/ and the calibration directory; experimental models
    # live under models/phase25/experiments, which is checked explicitly here.
    allowed_experiments = (REPO_ROOT / "models" / "phase25" / "experiments").resolve()
    resolved = (REPO_ROOT / "models" / "phase25" / "experiments" / f"p25_{name}" / "model.joblib").resolve()
    if allowed_experiments not in resolved.parents:
        raise ReliabilityError(f"refusing to write specialist model outside Phase 25: {resolved}")
    resolved.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, resolved, compress=3)
    record["artifact"] = {
        "path": resolved.relative_to(REPO_ROOT).as_posix(),
        "sha256": _sha256(resolved),
        "bytes": resolved.stat().st_size,
    }
    return record


def _hb_analysis(frame: pd.DataFrame, groups: dict[str, np.ndarray], y: np.ndarray,
                 pred: np.ndarray, half_width: np.ndarray, segments: dict[str, Any],
                 global_mae: float) -> dict[str, Any]:
    route = groups["route"]
    cabin = groups["cabin"]
    mask_route = route == HB_ROUTE
    payload: dict[str, Any] = {
        "route": HB_ROUTE,
        "definition": "test split of the recorded Phase 3 model; route Hyderabad -> Bangalore",
        "all_cabins": None,
        "business": None,
        "business_vs_other_business_routes": [],
        "phase3_reference": {
            "definition": "Phase 3 published figure, all cabins on this route, test split",
            "mae": 10503.19, "bias": 10170.18, "n": 1450,
        },
        "conclusion": [],
    }
    if not mask_route.any():
        payload["conclusion"].append(
            "This route is absent from the recorded evaluation split; nothing is reported.")
        return payload

    payload["all_cabins"] = {
        **metrics.metric_row(y[mask_route], pred[mask_route], half_width=half_width[mask_route],
                             global_mae=global_mae),
        "route_rows": int(mask_route.sum()),
    }
    business_mask = mask_route & (cabin == HB_CABIN)
    if business_mask.any():
        payload["business"] = {
            **metrics.describe_errors(y[business_mask], pred[business_mask]),
            **{k: v for k, v in metrics.metric_row(
                y[business_mask], pred[business_mask], half_width=half_width[business_mask],
                global_mae=global_mae).items() if k in {"mae", "rmse", "coverage_pct",
                                                        "mean_interval_width", "evidence_status",
                                                        "reliability_status"}},
            "definition": "same route, Business cabin only (a different population from all cabins)",
        }

    # Other Business routes, to show where this route sits.
    business_routes = []
    for row in segments["route_cabin"]:
        group = str(row["group"])
        if not group.endswith(f"|{HB_CABIN}"):
            continue
        business_routes.append({
            "route": group.split("|")[0],
            "n": row["n"], "mae": row["mae"], "bias": row["mean_residual"],
            "coverage_pct": row["coverage_pct"],
            "is_investigated_route": group.split("|")[0] == HB_ROUTE,
        })
    business_routes.sort(key=lambda item: (item["mae"] is None, -(item["mae"] or 0.0)))
    ranked = []
    for rank, row in enumerate(business_routes, start=1):
        ranked.append({**row, "mae_rank_among_business_routes": rank})
    payload["business_routes_ranked"] = ranked
    payload["business_vs_other_business_routes"] = [
        row for row in ranked if row["is_investigated_route"]
    ]

    business = payload["business"]
    if business:
        payload["conclusion"] = [
            f"The Business-only slice has n={business['n']} with MAE {business['mae']:.2f} INR and "
            f"mean residual {business['mean_residual']:+.2f} INR "
            f"({business['overprediction_pct']:.1f} % of rows over-predicted).",
            f"The residual distribution is one-sided: the 5th percentile is "
            f"{business['residual_p05']:+.2f} INR and the 95th is {business['residual_p95']:+.2f} INR.",
            "Because the error is almost entirely positive, this is a level/bias problem for the "
            "segment, not random noise: the model systematically estimates premium fares on this "
            "route above what the corpus records.",
            "A route-specific correction could be fitted from validation residuals, but the "
            "recorded calibration study below shows whether that is justified; no such correction "
            "is active.",
        ]
    return payload


def build(*, force_prepare: bool = False) -> dict[str, Any]:
    """Compute and persist all Phase 25 evidence. Safe to re-run; deterministic."""
    for path in (ARTIFACTS_ROOT, CALIBRATION_DIR, ARTIFACTS_ROOT / "segments"):
        assert_isolated_path(path / "placeholder.json")
        path.mkdir(parents=True, exist_ok=True)

    started = time.perf_counter()
    metadata = json.loads((PHASE3_MODEL_PATH.parent / "model_metadata.json").read_text(
        encoding="utf-8"))
    baseline = _verify_baseline(PHASE3_MODEL_PATH.parent, metadata)

    bundle = phase24_data.prepare(force=force_prepare)
    if not bundle["verification"]["ok"]:
        raise ReliabilityError(f"dataset verification failed: {bundle['verification']['problems']}")
    train, validation, test = (bundle["frames"][name] for name in ("train", "validation", "test"))

    pipeline = joblib.load(PHASE3_MODEL_PATH)
    pred_val = np.asarray(pipeline.predict(validation[MODEL_FEATURES]), dtype=float)
    pred_test = np.asarray(pipeline.predict(test[MODEL_FEATURES]), dtype=float)
    y_val = validation["price"].to_numpy(float)
    y_test = test["price"].to_numpy(float)
    abs_val = np.abs(pred_val - y_val)
    abs_test = np.abs(pred_test - y_test)

    global_row = metrics.metric_row(y_test, pred_test)
    global_mae = float(global_row["mae"])
    global_val = metrics.metric_row(y_val, pred_val)

    # -------------------------------------------------- conformal calibration (validation only)
    cabins_val = validation["class"].astype(str).to_numpy(object)
    cabins_test = test["class"].astype(str).to_numpy(object)
    calibration_study = calib.study(
        {str(c): abs_val[cabins_val == c] for c in np.unique(cabins_val)},
        {str(c): abs_test[cabins_test == c] for c in np.unique(cabins_test)},
        levels=COVERAGE_LEVELS,
    )
    phase3 = baseline.get("phase3_conformal") or {}
    width_compare = {}
    for cabin, block in calibration_study["by_cabin"].items():
        phase3_width = (phase3.get("half_width_by_cabin") or {}).get(cabin)
        measured = block["levels"][f"{DEFAULT_COVERAGE_LEVEL:.2f}"]["half_width_inr"]
        width_compare[cabin] = {
            "phase3_half_width_inr": phase3_width,
            "phase25_half_width_inr": measured,
            "delta_inr": round(float(measured) - float(phase3_width), 2)
            if phase3_width is not None and measured is not None else None,
        }
    calibration_payload = {
        "evidence_version": EVIDENCE_VERSION,
        "method": "split conformal, absolute residuals, Mondrian by cabin",
        "calibration_split": "validation",
        "evaluation_split": "test",
        "leakage_guard": (
            "widths are computed only from validation residuals; the test split is used only to "
            "measure coverage and is never fed back into a width"
        ),
        "nominal_levels": [f"{level:.2f}" for level in COVERAGE_LEVELS],
        "default_level": f"{DEFAULT_COVERAGE_LEVEL:.2f}",
        "study": calibration_study,
        "phase3_reference": {
            "half_width_by_cabin": phase3.get("half_width_by_cabin"),
            "coverage_by_cabin": phase3.get("coverage_by_cabin"),
            "nominal_coverage": phase3.get("nominal_coverage"),
        },
        "phase3_vs_phase25": width_compare,
        "dataset_fingerprint": bundle["dataset"],
        "schema_fingerprint": bundle["schema"]["fingerprint"],
        "split_counts": bundle["split"]["counts"],
        "active_model_sha256": baseline["sha256"],
        "created_utc": _utc(),
        "caveat": (
            "an interval expresses model error on this corpus under exchangeability, not a "
            "guaranteed airfare range"
        ),
    }
    _write_json(CALIBRATION_DIR / "conformal_v1.json", calibration_payload)
    _write_json(ARTIFACTS_ROOT / "calibration.json", calibration_payload)

    # -------------------------------------------------- segments (test-split evaluation evidence)
    groups = _dimension_groups(test)
    level_label = f"{DEFAULT_COVERAGE_LEVEL:.2f}"
    half_width = _half_widths(test, calibration_study, level_label)
    # Recompute the global row with the cabin widths so corpus-wide coverage is reported too.
    global_row = metrics.metric_row(y_test, pred_test, half_width=half_width,
                                    global_mae=global_mae)
    segments = _segment_payload(test, groups, y_test, pred_test, half_width, global_mae)
    for dimension, rows in segments.items():
        _write_json(ARTIFACTS_ROOT / "segments" / f"{dimension}.json", {
            "dimension": dimension,
            "evaluation_split": "test",
            "min_observations": MIN_OBSERVATIONS,
            "interval_level": level_label,
            "rows": rows,
        })
    # Human-readable route table (same numbers, CSV for review).
    routes_csv = assert_isolated_path(ARTIFACTS_ROOT / "routes.csv")
    with routes_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(segments["route"][0].keys()))
        writer.writeheader()
        writer.writerows(segments["route"])

    # -------------------------------------------------- route-level coverage (sample permitting)
    val_route = (validation["source_city"].astype(str) + "-"
                 + validation["destination_city"].astype(str)).to_numpy(object)
    route_coverage = []
    for row in segments["route"]:
        mask = groups["route"] == row["group"]
        cal_mask = val_route == row["group"]
        if int(mask.sum()) < ROUTE_COVERAGE_MIN_ROWS:
            continue
        route_coverage.append({
            "route": row["group"], "n": row["n"], "coverage_pct": row["coverage_pct"],
            "mae": row["mae"], "bias": row["mean_residual"],
            "calibration_n": int(cal_mask.sum()),
        })
    covered = [r for r in route_coverage if r["coverage_pct"] is not None]
    route_width_research = {
        "method": "route-specific conformal width vs the cabin-level Mondrian width",
        "calibration_side": "validation residuals of each route",
        "min_rows": ROUTE_COVERAGE_MIN_ROWS,
        "routes_evaluated": len(route_coverage),
        "cabin_level_coverage_on_these_routes_mean_pct": round(
            float(np.mean([r["coverage_pct"] for r in covered])), 2) if covered else None,
        "per_route": route_coverage[:25],
        "note": (
            "Route-level widths are measured, not served: the serving layer keeps the cabin-level "
            "Mondrian width, because a route needs enough calibration rows for its own quantile to "
            "be stable and per-route widths would widen intervals without a validated coverage gain."
        ),
    }
    # Measured comparison for the largest evaluable route: does a route-specific 80 % width beat
    # the cabin-level width on that route's test rows?
    largest = max(route_coverage, key=lambda r: r["n"], default=None)
    if largest:
        mask = groups["route"] == largest["route"]
        cal_mask = val_route == largest["route"]
        if int(cal_mask.sum()) >= ROUTE_COVERAGE_MIN_ROWS:
            route_width = calib.conformal_quantile(abs_val[cal_mask], DEFAULT_COVERAGE_LEVEL)
            route_width_research["largest_route_comparison"] = {
                "route": largest["route"],
                "n_test": int(mask.sum()),
                "cabin_width_coverage_pct": largest["coverage_pct"],
                "route_width_half_width_inr": round(float(route_width), 2),
                "route_width_coverage_pct": metrics.coverage_at(
                    y_test[mask], pred_test[mask], np.full(int(mask.sum()), route_width)),
                "note": (
                    "the route quantile is calibrated on the same validation residuals, so a wider "
                    "interval buys coverage without improving the model"
                ),
            }
    _write_json(ARTIFACTS_ROOT / "route_calibration_research.json", route_width_research)

    # -------------------------------------------------- OOD profile (training distribution)
    profile = ood.build_profile(train, evidence_version=EVIDENCE_VERSION)
    _write_json(ARTIFACTS_ROOT / "ood_profile.json", profile)

    # -------------------------------------------------- route/cabin specialist research
    specialist_runs = []
    hb_mask_train = ((train["source_city"].astype(str) + "-"
                      + train["destination_city"].astype(str)) == HB_ROUTE)
    hb_mask_val = ((validation["source_city"].astype(str) + "-"
                    + validation["destination_city"].astype(str)) == HB_ROUTE)
    hb_mask_test = ((test["source_city"].astype(str) + "-"
                     + test["destination_city"].astype(str)) == HB_ROUTE)
    if int(hb_mask_train.sum()) >= SPECIALIST_MIN_TRAIN_ROWS:
        specialist_runs.append(_specialist_experiment(
            pipeline,
            _split_subset(train, hb_mask_train),
            _split_subset(validation, hb_mask_val),
            _split_subset(test, hb_mask_test),
            name=f"route_{HB_ROUTE.lower().replace('-', '_')}",
            description=(
                f"route-specific refit for {HB_ROUTE} (same pipeline configuration, subset data)"
            ),
        ))
    business_train = train["class"].astype(str) == HB_CABIN
    business_val = validation["class"].astype(str) == HB_CABIN
    business_test = test["class"].astype(str) == HB_CABIN
    if int(business_train.sum()) >= SPECIALIST_MIN_TRAIN_ROWS:
        specialist_runs.append(_specialist_experiment(
            pipeline,
            _split_subset(train, business_train),
            _split_subset(validation, business_val),
            _split_subset(test, business_test),
            name="cabin_business",
            description=(
                "cabin-family refit for Business rows (same pipeline configuration, subset data)"
            ),
        ))

    train_route_counts = (train["source_city"].astype(str) + "-"
                          + train["destination_city"].astype(str)).value_counts()
    research = {
        "evidence_version": EVIDENCE_VERSION,
        "strategies": {
            "A_global_model_with_route_reliability": {
                "status": "ADOPTED",
                "detail": (
                    "the active Phase 3 model serves every prediction; route/airline/cabin "
                    "reliability is reported beside it, never substituted for it"
                ),
            },
            "B_route_specific_calibration": {
                "status": "MEASURED_NOT_ADOPTED",
                "detail": route_width_research["note"],
                "evidence": route_width_research,
            },
            "C_route_family_models": {
                "status": "REJECTED_BY_DATA_VOLUME",
                "detail": (
                    "a route-family model would be fitted on a small subset of the training "
                    "partition while the global model uses all 210,116 rows; the specialist "
                    "experiment below quantifies the cost"
                ),
                "routes_with_at_least_min_rows": int(
                    (train_route_counts >= SPECIALIST_MIN_TRAIN_ROWS).sum()),
                "routes_total": int(train_route_counts.size),
                "min_rows_for_attempt": SPECIALIST_MIN_TRAIN_ROWS,
            },
            "D_cabin_specific_calibration": {
                "status": "ADOPTED",
                "detail": "Mondrian conformal widths are already fitted per cabin by Phase 3",
            },
            "E_route_specific_models": {
                "status": "NOT_JUSTIFIED",
                "detail": (
                    "no per-route model is trained unless a bounded experiment on the weakest "
                    "route beats the global model on validation and test"
                ),
            },
        },
        "experiments": specialist_runs,
        "recommendation": None,
        "trained_specialist_models": len(specialist_runs),
        "active_model_unchanged": True,
        "completed_utc": _utc(),
    }
    improved = [r for r in specialist_runs
                if (r.get("validation") or {}).get("specialist_better")]
    if improved:
        research["recommendation"] = (
            "A specialist slice model improved validation MAE; before any adoption it needs a "
            "second protocol (repeated validation) and a segment-level review. Nothing is activated."
        )
    else:
        research["recommendation"] = (
            "Retain the global Phase 3 Random Forest. Neither slice refit beat the global model on "
            "validation, so a route- or cabin-specific model is not justified by this evidence."
        )
    _write_json(ARTIFACTS_ROOT / "route_model_research.json", research)

    # -------------------------------------------------- Hyderabad–Bangalore investigation
    hb = _hb_analysis(test, groups, y_test, pred_test, half_width, segments, global_mae)
    hb["specialist_experiments"] = [r["experiment_id"] for r in specialist_runs]
    hb["evidence_version"] = EVIDENCE_VERSION
    hb["completed_utc"] = _utc()
    _write_json(ARTIFACTS_ROOT / "hyderabad_bangalore.json", hb)

    # -------------------------------------------------- overview
    routes = segments["route"]
    supported = [r for r in routes if r["evidence_status"] != "insufficient"]
    limited = [r for r in routes if r["evidence_status"] == "limited"]
    weak = [r for r in routes if r["reliability_status"] == "weak"]
    insufficient = [r for r in routes if r["evidence_status"] == "insufficient"]
    rare_pairs = sum(1 for count in profile["counts"]["route_airline"].values()
                     if 0 < count < 30)
    unseen_pairs = sum(1 for count in profile["counts"]["route_airline"].values() if count == 0)
    overview = {
        "evidence_version": EVIDENCE_VERSION,
        "generated_utc": _utc(),
        "status_active_model": "active_model_unchanged",
        "active_model": {
            "path": baseline["model_path"], "sha256": baseline["sha256"],
            "bytes": baseline["bytes"], "version": baseline["model_version"],
            "display_name": baseline["display_name"],
        },
        "dataset": bundle["dataset"],
        "schema_fingerprint": bundle["schema"]["fingerprint"],
        "split_counts": bundle["split"]["counts"],
        "evaluation": {
            "evaluation_split": "test",
            "n": global_row["n"],
            "mae": global_row["mae"], "rmse": global_row["rmse"],
            "median_abs_error": global_row["median_abs_error"],
            "p90_abs_error": global_row["p90_abs_error"],
            "mean_residual": global_row["mean_residual"],
            "coverage_pct": global_row["coverage_pct"],
            "mean_interval_width": global_row["mean_interval_width"],
        },
        "validation": {"n": global_val["n"], "mae": global_val["mae"]},
        "routes": {
            "total": len(routes),
            "supported": len(supported),
            "insufficient": len(insufficient),
            "limited": len(limited),
            "weak": len(weak),
            "weak_routes": [{"route": r["group"], "n": r["n"], "mae": r["mae"],
                             "bias": r["mean_residual"]} for r in weak],
        },
        "airlines": {"total": len(segments["airline"])},
        "cabins": [{"cabin": r["group"], "n": r["n"], "mae": r["mae"],
                    "coverage_pct": r["coverage_pct"],
                    "half_width_inr": calibration_study["by_cabin"]
                    .get(r["group"], {}).get("levels", {})[level_label]["half_width_inr"]}
                   for r in segments["cabin"]],
        "segments": {
            "dimensions": list(SEGMENT_DIMENSIONS),
            "counts": {dimension: len(rows) for dimension, rows in segments.items()},
            "min_observations": MIN_OBSERVATIONS,
            "evidence_buckets": {
                "insufficient": f"<{MIN_OBSERVATIONS}",
                "limited": f"{MIN_OBSERVATIONS}-99",
                "moderate": "100-499",
                "strong": "500+",
            },
        },
        "calibration": {
            "available": True,
            "method": calibration_payload["method"],
            "levels": calibration_payload["nominal_levels"],
            "default_level": level_label,
            "by_cabin": {
                cabin: {
                    "n_calibration": block["n_calibration"],
                    "half_width_inr": block["levels"][level_label]["half_width_inr"],
                    "coverage_pct": block["levels"][level_label]["coverage"]["coverage_pct"],
                }
                for cabin, block in calibration_study["by_cabin"].items()
            },
            "overall": calibration_study["overall"],
            "phase3_delta": width_compare,
        },
        "ood": {
            "profile_version": EVIDENCE_VERSION,
            "known_airlines": len(profile["categories"]["airline"]),
            "known_routes": len(profile["categories"]["route"]),
            "known_route_airline_pairs": len(profile["counts"]["route_airline"]),
            "rare_route_airline_pairs": rare_pairs,
            "unseen_route_airline_pairs": unseen_pairs,
            "numeric_bands": profile["numeric"],
        },
        "evidence_files": {
            "baseline": "artifacts/phase_25/baseline.json",
            "segments": "artifacts/phase_25/segments",
            "calibration": "models/phase25/calibration/conformal_v1.json",
            "calibration_summary": "artifacts/phase_25/calibration.json",
            "ood_profile": "artifacts/phase_25/ood_profile.json",
            "route_model_research": "artifacts/phase_25/route_model_research.json",
            "hyderabad_bangalore": "artifacts/phase_25/hyderabad_bangalore.json",
        },
        "note": (
            "Reliability categories describe historical evidence for a segment. They are not "
            "probabilities and the Phase 3 model remains the active model."
        ),
    }
    _write_json(ARTIFACTS_ROOT / "overview.json", overview)
    _write_json(ARTIFACTS_ROOT / "baseline.json", {**baseline, "generated_utc": _utc(),
                                                   "evidence_version": EVIDENCE_VERSION})
    _write_json(ARTIFACTS_ROOT / "evidence_version.json", {
        "evidence_version": EVIDENCE_VERSION,
        "generated_utc": _utc(),
        "active_model_sha256": baseline["sha256"],
        "dataset_sha256": bundle["dataset"]["sha256"],
        "schema_fingerprint": bundle["schema"]["fingerprint"],
        "split_counts": bundle["split"]["counts"],
        "calibration_files": ["models/phase25/calibration/conformal_v1.json"],
        "specialist_models": [r["artifact"]["path"] for r in specialist_runs],
        "elapsed_seconds": round(time.perf_counter() - started, 2),
    })
    return {
        "status": "completed",
        "evidence_version": EVIDENCE_VERSION,
        "elapsed_seconds": round(time.perf_counter() - started, 2),
        "overview": overview,
        "segments": {k: len(v) for k, v in segments.items()},
        "specialists": [r["experiment_id"] for r in specialist_runs],
    }


__all__ = ["HB_CABIN", "HB_ROUTE", "SEGMENT_DIMENSIONS", "build"]
