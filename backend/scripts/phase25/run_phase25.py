"""Run the Phase 25 evidence build.

    PYTHONPATH=. ./.venv/Scripts/python.exe backend/scripts/phase25/run_phase25.py

Writes under ``artifacts/phase_25`` and ``models/phase25`` only. It never writes to
``models/phase3``, never promotes a model and never retrains the active model.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.ml.reliability.build import build  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Phase 25 reliability evidence")
    parser.add_argument("--force-prepare", action="store_true",
                        help="rebuild the dataset cache instead of reusing it")
    args = parser.parse_args()
    result = build(force_prepare=args.force_prepare)
    condensed = {
        "status": result["status"],
        "evidence_version": result["evidence_version"],
        "elapsed_seconds": result["elapsed_seconds"],
        "segments": result["segments"],
        "specialists": result["specialists"],
        "routes": result["overview"]["routes"],
        "calibration": {
            cabin: block
            for cabin, block in result["overview"]["calibration"]["by_cabin"].items()
        },
    }
    print(json.dumps(condensed, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
