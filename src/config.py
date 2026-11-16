"""Configuration and logging helpers shared by the Phase 2 pipeline."""
from __future__ import annotations

import json
import logging
import os
import sys
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = REPO_ROOT / "config" / "pipeline.yaml"


def load_config(path: Path | str | None = None) -> dict[str, Any]:
    """Load pipeline YAML. Relative paths inside it resolve against the repo root."""
    with open(path or CONFIG_PATH, encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
    # allow env override of the data root for CI / sandboxes
    data_root = os.environ.get("AIRFARE_DATA_ROOT")
    if data_root:
        for key in ("raw_dir", "external_dir", "interim_dir", "processed_dir",
                    "features_dir", "manifests_dir", "splits_dir"):
            cfg["paths"][key] = str(Path(data_root) / Path(cfg["paths"][key]).name)
    cfg["_repo_root"] = str(REPO_ROOT)
    return cfg


def path_of(cfg: dict[str, Any], key: str) -> Path:
    return REPO_ROOT / cfg["paths"][key]


def get_logger(name: str = "airfare", level: str = "INFO") -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
                              datefmt="%H:%M:%S")
        )
        logger.addHandler(handler)
        logger.setLevel(getattr(logging, level.upper(), logging.INFO))
        logger.propagate = False
    return logger


def write_json(obj: Any, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2, default=str)
    return path


def read_json(path: Path) -> Any:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)
