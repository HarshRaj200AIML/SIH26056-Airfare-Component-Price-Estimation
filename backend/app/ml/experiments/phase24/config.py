"""Phase 24 configuration: paths, guards, bounded budgets and experiment identity.

Every value here is a *bound*: trial counts, screening sample sizes, CV folds. There is no code path
that can start an unbounded search, and nothing here writes outside the two research directories.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[5]

# ---------------------------------------------------------------- active model (immutable)
PHASE3_MODEL_PATH = REPO_ROOT / "models" / "phase3" / "best_model.joblib"
PHASE3_MODEL_SHA256 = "da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4"
PHASE3_METADATA_PATH = REPO_ROOT / "models" / "phase3" / "model_metadata.json"
PHASE3_FEATURE_SCHEMA = REPO_ROOT / "models" / "phase3" / "feature_schema.json"

# ---------------------------------------------------------------- research output (isolated)
MODELS_ROOT = REPO_ROOT / "models" / "phase24"
EXPERIMENTS_DIR = MODELS_ROOT / "experiments"
ARTIFACTS_ROOT = REPO_ROOT / "artifacts" / "phase_24"
CACHE_DIR = ARTIFACTS_ROOT / "cache"
LOGS_DIR = ARTIFACTS_ROOT / "logs"
REPORTS_DIR = REPO_ROOT / "reports" / "phase24"

DATASET_PATH = REPO_ROOT / "data" / "raw" / "kaggle_flight_price_prediction_2022.csv"
DATASET_SHA256 = "c27377aa4451d4427794523f3292dd2c2dc312f29c6d880aef4df1dcf1aaf7a3"

# ---------------------------------------------------------------- protocol constants
SEED = 42
EXPECTED_ROWS = 300_153
EXPECTED_SPLIT = {"train": 210_116, "validation": 45_004, "test": 45_033}
EXPECTED_FEATURES = 20
EXPECTED_TRANSFORMED_FEATURES = 75
EXPECTED_PHASE3_TEST = {"mae": 2613.2787, "rmse": 4739.3159, "r2": 0.953121}

# Reproduction tolerances: a deterministic re-fit must land within these bounds of the recorded Phase 3
# numbers. Anything larger is a discrepancy to report, not to explain away.
REPRO_MAE_TOLERANCE_INR = 1.0
REPRO_RMSE_TOLERANCE_INR = 1.0
REPRO_R2_TOLERANCE = 0.0005

# ---------------------------------------------------------------- compute budget
# Bounded on purpose. Screening fits run on a fixed training subsample (Phase 3's own convention);
# only finalists and frozen candidates are refit on the full training partition.
SCREEN_TRAIN_ROWS = 60_000
SCREEN_VAL_ROWS = 15_000
FINAL_TRAIN_FULL = True
CV_FOLDS = 3
CV_ROWS = 60_000
MAX_CANDIDATES_PER_FAMILY = 8
SEGMENT_MIN_ROWS = 50
ENSEMBLE_WEIGHT_STEP = 0.1
TREE_JOBS = int(os.environ.get("PHASE24_JOBS", "8"))

STATUS_EXPERIMENTAL = "experimental_not_active"


class Phase24Error(RuntimeError):
    """Raised when a Phase 24 guard refuses to proceed."""


def assert_isolated_path(path: Path) -> Path:
    """Refuse to write anywhere that is not Phase 24 research storage."""
    resolved = Path(path).resolve()
    allowed = (EXPERIMENTS_DIR.resolve(), ARTIFACTS_ROOT.resolve(), REPORTS_DIR.resolve())
    if not any(resolved == a or a in resolved.parents for a in allowed):
        raise Phase24Error(f"refusing to write outside Phase 24 research storage: {resolved}")
    if resolved == PHASE3_MODEL_PATH.resolve():
        raise Phase24Error("refusing to write to the active Phase 3 model")
    return resolved


@dataclass(frozen=True)
class ExperimentConfig:
    """One experiment's complete, reproducible definition."""

    experiment_id: str
    model_family: str
    model_name: str
    hyperparameters: dict[str, Any]
    stage: str  # screen | final | frozen | ensemble | baseline
    seed: int = SEED
    train_rows: int = 0
    validation_rows: int = 0
    notes: str = ""
    early_stopping: bool = False
    tags: tuple[str, ...] = field(default_factory=tuple)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def make_experiment_id(model_family: str, stage: str, hyperparameters: dict[str, Any],
                       tag: str = "") -> str:
    """Deterministic, human-readable experiment id (same config -> same id)."""
    payload = f"{model_family}|{stage}|{tag}|{sorted(hyperparameters.items(), key=lambda kv: kv[0])}"
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:8]
    slug = model_family.replace(" ", "_")[:28]
    suffix = f"_{tag}" if tag else ""
    return f"p24_{stage}_{slug}{suffix}_{digest}"


def ensure_dirs() -> None:
    for path in (MODELS_ROOT, EXPERIMENTS_DIR, ARTIFACTS_ROOT, CACHE_DIR, LOGS_DIR, REPORTS_DIR):
        path.mkdir(parents=True, exist_ok=True)
