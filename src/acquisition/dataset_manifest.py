"""Build and validate dataset_manifest.json (provenance record for every corpus we touch).

The manifest is the audit trail: source, owner, licence, retrieval time, hash, shape and the
limitations we have actually verified. A dataset whose licence cannot be verified is marked
``licence_status: pending_approval`` and must not be redistributed.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src.acquisition.download_dataset import sha256_of
from src.config import get_logger, load_config, path_of, read_json, write_json

log = get_logger("manifest")


def build_manifest(cfg: dict, role: str = "primary") -> dict:
    spec = cfg["datasets"][role]
    raw_path = path_of(cfg, "raw_dir") / spec["file_name"]
    if not raw_path.exists():
        raise FileNotFoundError(
            f"raw file not found: {raw_path}. Run src.acquisition.download_dataset first."
        )
    df = pd.read_csv(raw_path)
    actual_rows, actual_cols = df.shape
    reported = spec.get("expected_row_count_reported")
    manifest = {
        "dataset_name": spec["dataset_name"],
        "role": role,
        "source_url": spec["canonical_url"],
        "canonical_file": spec.get("canonical_file"),
        "download_url_used": spec.get("mirror_url"),
        "secondary_mirror_checked": spec.get("secondary_mirror_url"),
        "source_owner": spec["source_owner"],
        "acquisition_date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "licence": spec["licence"],
        "licence_url": spec.get("licence_url"),
        "licence_status": "verified_on_canonical_page"
        if spec.get("licence_url")
        else "pending_approval",
        "file_name": spec["file_name"],
        "file_size": raw_path.stat().st_size,
        "sha256": sha256_of(raw_path),
        "row_count": int(actual_rows),
        "column_count": int(actual_cols),
        "columns": list(df.columns),
        "data_period": spec.get("data_period"),
        "target_column": spec.get("target_column"),
        "row_count_reported_by_publisher": reported,
        "row_count_difference_vs_publisher": (int(actual_rows) - int(reported)) if reported else None,
        "limitations": spec.get("limitations", []),
        "redistribution": "permitted (CC0)" if "CC0" in spec["licence"] else "restricted - do not redistribute",
        "immutable_raw_copy": str(raw_path.relative_to(Path(cfg["_repo_root"]))),
    }
    return manifest


def write_manifest(role: str = "primary") -> Path:
    cfg = load_config()
    manifest = build_manifest(cfg, role)
    out = path_of(cfg, "manifests_dir") / "dataset_manifest.json"
    write_json(manifest, out)
    log.info("manifest written: %s", out)
    print(json.dumps({k: manifest[k] for k in
                      ("dataset_name", "licence", "sha256", "row_count", "column_count")}, indent=2))
    return out


def check_manifest() -> bool:
    """Structural validation of the manifest against the Phase 2 required fields."""
    cfg = load_config()
    path = path_of(cfg, "manifests_dir") / "dataset_manifest.json"
    if not path.exists():
        log.error("no manifest at %s", path)
        return False
    m = read_json(path)
    required = ["dataset_name", "source_url", "source_owner", "acquisition_date", "licence",
                "file_name", "file_size", "sha256", "row_count", "column_count",
                "data_period", "limitations"]
    missing = [k for k in required if k not in m or m[k] in (None, "", [])]
    if missing:
        log.error("manifest missing required fields: %s", missing)
        return False
    log.info("manifest valid (%d fields, licence=%s)", len(m), m["licence"])
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    sys.exit(0 if (check_manifest() if args.check else write_manifest()) else 1)
