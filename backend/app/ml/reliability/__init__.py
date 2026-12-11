"""Phase 25 — route-specific reliability, uncertainty and confidence evidence.

The package is split into pure, testable pieces (``metrics``, ``calibration``, ``ood``, ``decisions``)
and one builder (``build``) that produces the read-only evidence the API serves. Nothing here loads a
model during a request, and nothing here can promote or replace the Phase 3 artefact.
"""

from .config import (
    ARTIFACTS_ROOT,
    CALIBRATION_DIR,
    EVIDENCE_VERSION,
    MIN_OBSERVATIONS,
    PHASE3_MODEL_SHA256,
    RELIABILITY_CATEGORIES,
)

__all__ = [
    "ARTIFACTS_ROOT",
    "CALIBRATION_DIR",
    "EVIDENCE_VERSION",
    "MIN_OBSERVATIONS",
    "PHASE3_MODEL_SHA256",
    "RELIABILITY_CATEGORIES",
]
