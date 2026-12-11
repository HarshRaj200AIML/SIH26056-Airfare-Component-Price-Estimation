"""Build the Phase 26 evidence.

    PYTHONPATH=. ./.venv/Scripts/python.exe backend/scripts/phase26/run_phase26.py

Reads the prepared Phase 24 cache, the served Phase 3 pipeline and the Phase 25 reliability
artifacts. Writes only under ``artifacts/phase_26``, ``models/phase26`` and (for the optional
experiment records) the same two directories. Never writes to ``models/phase3``, never retrains the
active model and never promotes an experiment.
"""

from __future__ import annotations

import hashlib
import json
import platform
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.ml.experiments.phase24 import data as phase24_data  # noqa: E402
from backend.app.ml.experiments.phase26 import experiments as phase26_experiments  # noqa: E402
from backend.app.services.temporal_intelligence import analytics  # noqa: E402

PHASE3_MODEL = REPO_ROOT / "models" / "phase3" / "best_model.joblib"
PHASE3_CONFORMAL = REPO_ROOT / "models" / "phase3" / "conformal.json"
PHASE25_SEGMENTS = REPO_ROOT / "artifacts" / "phase_25" / "segments"
ARTIFACTS = REPO_ROOT / "artifacts" / "phase_26"
MODELS = REPO_ROOT / "models" / "phase26"

EXPECTED_HASH = "da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4"
EXPECTED_BYTES = 8_153_468
CANONICAL = {
    "airline": "IndiGo", "source_city": "Delhi", "destination_city": "Mumbai",
    "duration": 2.17, "stops": "zero", "days_left": 15, "cabin": "Economy",
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _dump(relative: str, payload: Any) -> Path:
    path = ARTIFACTS / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def _baseline(bundle: dict[str, Any], pipeline: Any) -> dict[str, Any]:
    from src.inference.predict import FarePredictor

    digest = _sha256(PHASE3_MODEL)
    if digest != EXPECTED_HASH:
        raise SystemExit(f"Refusing to continue: Phase 3 model hash changed ({digest})")
    if PHASE3_MODEL.stat().st_size != EXPECTED_BYTES:
        raise SystemExit("Refusing to continue: Phase 3 model size changed")
    canonical = FarePredictor(PHASE3_MODEL.parent).predict(CANONICAL)
    conformal = json.loads(PHASE3_CONFORMAL.read_text(encoding="utf-8"))
    dataset = bundle["dataset"]
    split = bundle["split"]
    return {
        "phase": 26,
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "python": platform.python_version(),
        "model": {
            "path": "models/phase3/best_model.joblib",
            "sha256": digest,
            "sha256_expected": EXPECTED_HASH,
            "sha256_matches": digest == EXPECTED_HASH,
            "bytes": PHASE3_MODEL.stat().st_size,
            "version": "phase3-v1.0.0",
            "estimator": type(pipeline.steps[-1][1]).__name__,
            "pipeline_steps": [name for name, _ in pipeline.steps],
            "features": int(bundle["meta"]["model_features"]),
        },
        "dataset": {
            "path": dataset["path"],
            "sha256": dataset["sha256"],
            "bytes": dataset["bytes"],
            "raw_rows": bundle["meta"]["raw_rows"],
            "feature_rows": bundle["meta"]["feature_rows"],
            "cache": "artifacts/phase_24/cache/prepared_phase24.joblib",
        },
        "splits": {
            "strategy": bundle["meta"]["split_strategy"],
            "protocol": bundle["meta"]["split_protocol"],
            "counts": split["counts"],
            "groups_disjoint": split["groups_disjoint"],
            "row_ids_sha256": split["row_ids_sha256"],
        },
        "canonical_prediction": {
            "input": CANONICAL,
            "predicted_fare": canonical["predicted_fare"],
            "expected": 3390.58,
            "matches": abs(float(canonical["predicted_fare"]) - 3390.58) < 0.01,
            "interval": [canonical.get("interval_lower"), canonical.get("interval_upper")],
            "interval_source": canonical.get("interval_source"),
        },
        "conformal": conformal,
        "recorded_test_metrics": {
            "mae": 2613.2787,
            "rmse": 4739.3159,
            "r2": 0.953121,
            "note": "recorded by Phase 3; quoted, not recomputed here",
        },
    }


def main() -> int:
    started = time.perf_counter()
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    MODELS.mkdir(parents=True, exist_ok=True)
    (MODELS / "experiments").mkdir(exist_ok=True)
    (MODELS / "calibration").mkdir(exist_ok=True)

    bundle = phase24_data.prepare()
    frames = bundle["frames"]
    train, validation, test = frames["train"], frames["validation"], frames["test"]
    corpus = pd.concat([train, validation, test], ignore_index=True)
    pipeline = joblib.load(PHASE3_MODEL)

    baseline = _baseline(bundle, pipeline)
    _dump("baseline.json", baseline)

    quality = analytics.data_quality(corpus, dataset=baseline["dataset"])
    _dump("data_quality.json", quality)
    _dump("overview.json", analytics.overview(corpus, baseline, quality=quality))
    _dump("fare_distribution.json", analytics.fare_distribution(corpus))
    _dump("booking_windows.json", analytics.booking_windows(corpus))
    _dump("routes.json", analytics.routes(corpus, PHASE25_SEGMENTS))
    _dump("airlines.json", analytics.airlines(corpus, PHASE25_SEGMENTS))
    _dump("cabins.json", analytics.cabins(corpus))
    _dump("data_limitations.json", analytics.data_limitations())

    research = phase26_experiments.run(pipeline, train, validation, test,
                                       MODELS / "experiments")
    _dump("experiments.json", {
        "generated_utc": baseline["generated_utc"],
        "seed": research["seed"],
        "sample_rows": research["sample_rows"],
        "experiments": research["experiments"],
    })
    calibration_path = MODELS / "calibration" / "conformal_v1.json"
    calibration_path.write_text(json.dumps({
        "generated_utc": baseline["generated_utc"],
        **research["calibration"],
        "active_model_note": "Phase 25 served intervals are unchanged.",
    }, indent=2) + "\n", encoding="utf-8")

    _dump("forecast_research.json", {
        "generated_utc": baseline["generated_utc"],
        "capability": analytics.CAPABILITY,
        "target": (
            "conditional fare distribution across the booking window — not a future time-series "
            "forecast"
        ),
        "why_no_time_series": [
            "no departure date column in the corpus",
            "no booking timestamp column in the corpus",
            "days_left is a booking window, not a date",
            "a random group-disjoint split is not chronological validation",
        ],
        "protocol": {
            "fit": "recorded train split only, deterministic subsample",
            "calibration": "validation split only",
            "reporting": "test split, untouched",
            "preprocessing": "cloned from the served Phase 3 transformer",
        },
        "experiments": research["experiments"],
        "calibration": research["calibration"],
        "decision": {
            "promoted": False,
            "active_model": "Phase 3 Random Forest",
            "reason": (
                "Phase 26 experiments are research artifacts. Promotion would need a separate, "
                "approved evaluation and is explicitly out of scope."
            ),
        },
    })

    _dump("build_summary.json", {
        "generated_utc": baseline["generated_utc"],
        "elapsed_seconds": round(time.perf_counter() - started, 2),
        "artifacts": sorted(path.name for path in ARTIFACTS.glob("*.json")),
        "model_artifacts": sorted(
            str(path.relative_to(REPO_ROOT)).replace("\\", "/")
            for path in MODELS.rglob("*.joblib")
        ),
        "status": "COMPLETE WITH LIMITATIONS",
        "capability_code": analytics.CAPABILITY["code"],
    })
    print(json.dumps({
        "status": "ok",
        "elapsed_seconds": round(time.perf_counter() - started, 2),
        "experiments": [item["experiment_id"] for item in research["experiments"]],
        "calibration": research["calibration"]["levels"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
