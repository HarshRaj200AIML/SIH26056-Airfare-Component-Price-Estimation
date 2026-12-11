"""Phase 25 configuration: paths, sample thresholds and decision constants.

Every sample threshold is an operational rule of thumb, not a statistical guarantee. They are
configurable (constructor arguments / environment) and documented in
``docs/phase_25/02_ROUTE_RELIABILITY_DESIGN.md``.
"""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]

# ------------------------------------------------------------------ active model (immutable)
PHASE3_MODEL_PATH = REPO_ROOT / "models" / "phase3" / "best_model.joblib"
PHASE3_MODEL_SHA256 = "da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4"
PHASE3_CONFORMAL_PATH = REPO_ROOT / "models" / "phase3" / "conformal.json"

# ------------------------------------------------------------------ Phase 25 output (isolated)
ARTIFACTS_ROOT = REPO_ROOT / "artifacts" / "phase_25"
CALIBRATION_DIR = REPO_ROOT / "models" / "phase25" / "calibration"
CACHE_DIR = ARTIFACTS_ROOT / "cache"
LOGS_DIR = ARTIFACTS_ROOT / "logs"

#: Bumped whenever the evidence schema or the decision rules change. Servers and clients can use it
#: to detect that they are looking at stale precomputed evidence.
EVIDENCE_VERSION = "phase25-v1.0.0"

# ------------------------------------------------------------------ sample thresholds
#: Fewer observations than this: no defensible assessment (INSUFFICIENT_EVIDENCE).
MIN_OBSERVATIONS = int(os.environ.get("PHASE25_MIN_OBSERVATIONS", "30"))
#: Below this count the segment is "limited" evidence, even when its error is acceptable.
LIMITED_OBSERVATIONS = 100
#: From this count onward a segment is "strong" evidence, subject to its error.
STRONG_OBSERVATIONS = 500

#: A segment is weak when its MAE is this multiple of the global MAE.
WEAK_MAE_MULTIPLIER = 1.5
#: Systematic bias is material when |mean residual| exceeds this share of the segment MAE.
MATERIAL_BIAS_RATIO = 0.5
#: Per-route calibration is reported only when the route has at least this many test rows.
ROUTE_COVERAGE_MIN_ROWS = 500
#: A route+airline pair seen fewer times than this in training is "rare", not "unseen".
RARE_COMBINATION_MIN_ROWS = 30
#: The OOD numeric band: values outside the training 1st-99th percentile are "statistical unusual".
OOD_LOW_PERCENTILE = 0.01
OOD_HIGH_PERCENTILE = 0.99
#: A feature further than this many robust deviations (IQR units) outside the band is "high".
OOD_HIGH_SEVERITY_IQR = 3.0

#: Nominal coverage levels the calibration study measures.
COVERAGE_LEVELS = (0.80, 0.90, 0.95)
#: The level the serving layer uses by default (matches the Phase 3 interval).
DEFAULT_COVERAGE_LEVEL = 0.80

RELIABILITY_CATEGORIES = (
    "HIGH",
    "MODERATE",
    "LOW",
    "INSUFFICIENT_EVIDENCE",
    "UNSUPPORTED_INPUT",
)

FALLBACK_OUTCOMES = (
    "PREDICTION_AVAILABLE",
    "PREDICTION_WITH_WARNING",
    "INSUFFICIENT_ROUTE_EVIDENCE",
    "OOD_WARNING",
    "UNSUPPORTED_INPUT",
    "CALIBRATION_UNAVAILABLE",
)

EVIDENCE_STATUS = {
    "insufficient": f"fewer than {MIN_OBSERVATIONS} observations",
    "limited": f"{MIN_OBSERVATIONS}-{LIMITED_OBSERVATIONS}-1 observations",
    "moderate": f"{LIMITED_OBSERVATIONS}-{STRONG_OBSERVATIONS}-1 observations",
    "strong": f"{STRONG_OBSERVATIONS}+ observations",
}


class ReliabilityError(RuntimeError):
    """Raised when a Phase 25 guard refuses to proceed."""


def assert_isolated_path(path: Path) -> Path:
    """Refuse to write anywhere but Phase 25 evidence or calibration storage."""
    resolved = Path(path).resolve()
    allowed = (ARTIFACTS_ROOT.resolve(), CALIBRATION_DIR.resolve())
    if not any(resolved == root or root in resolved.parents for root in allowed):
        raise ReliabilityError(f"refusing to write outside Phase 25 storage: {resolved}")
    if resolved == PHASE3_MODEL_PATH.resolve():
        raise ReliabilityError("refusing to write to the active Phase 3 model")
    return resolved


def evidence_status(rows: int) -> str:
    """Operational evidence bucket for a sample count."""
    if rows < MIN_OBSERVATIONS:
        return "insufficient"
    if rows < LIMITED_OBSERVATIONS:
        return "limited"
    if rows < STRONG_OBSERVATIONS:
        return "moderate"
    return "strong"


__all__ = [
    "ARTIFACTS_ROOT",
    "CACHE_DIR",
    "CALIBRATION_DIR",
    "COVERAGE_LEVELS",
    "DEFAULT_COVERAGE_LEVEL",
    "EVIDENCE_STATUS",
    "EVIDENCE_VERSION",
    "FALLBACK_OUTCOMES",
    "LIMITED_OBSERVATIONS",
    "MATERIAL_BIAS_RATIO",
    "MIN_OBSERVATIONS",
    "RELIABILITY_CATEGORIES",
    "REPO_ROOT",
    "STRONG_OBSERVATIONS",
    "WEAK_MAE_MULTIPLIER",
    "ReliabilityError",
    "assert_isolated_path",
    "evidence_status",
]
