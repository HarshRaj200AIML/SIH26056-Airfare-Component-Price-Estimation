"""Phase 24 CLI — bounded model research study.

Usage (from the repository root):

    PYTHONPATH=. ./.venv/Scripts/python.exe backend/scripts/phase24/run_phase24.py --stage prepare
    PYTHONPATH=. ./.venv/Scripts/python.exe backend/scripts/phase24/run_phase24.py --stage baseline
    PYTHONPATH=. ./.venv/Scripts/python.exe backend/scripts/phase24/run_phase24.py --stage all

Stages run in protocol order regardless of the order given. Nothing is deployed, nothing is promoted and
the Phase 3 model is never written: its hash is verified before and after every experiment.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def main() -> int:
    from backend.app.ml.experiments.phase24 import study

    parser = argparse.ArgumentParser(description="Phase 24 model research study")
    parser.add_argument("--stage", action="append", choices=[*study.ORDER, "all"], default=None,
                        help="stage(s) to run; repeatable; default is every stage")
    parser.add_argument("--force-prepare", action="store_true",
                        help="rebuild the verified dataset cache instead of reusing it")
    parser.add_argument("--family", action="append", default=None,
                        help="limit screening to a model family (repeatable)")
    args = parser.parse_args()

    stages = study.ORDER if (not args.stage or "all" in args.stage) else args.stage
    try:
        results = study.run(stages, force_prepare=args.force_prepare, families=args.family)
    except Exception as exc:
        print(json.dumps({"status": "failed", "error": f"{type(exc).__name__}: {exc}"}, indent=2))
        return 1

    condensed = {
        name: {k: v for k, v in payload.items()
               if k in {"stage", "status", "elapsed_seconds", "experiment_id", "completed", "failed",
                        "candidates", "seconds", "reproduced", "frozen_experiment_id",
                        "validation_mae", "finalists_per_family", "rows", "files",
                        "stopped_at", "reason"}}
        for name, payload in results.items() if isinstance(payload, dict)
    }
    print(json.dumps({"status": (results.get("stopped_at") and "stopped") or "ok", "stages": condensed},
                     indent=2, default=str))
    return 0 if not results.get("stopped_at") else 2


if __name__ == "__main__":
    raise SystemExit(main())
