"""Fingerprints: dataset, feature schema, split. Used to prove an experiment's provenance."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pandas as pd


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            digest.update(block)
    return digest.hexdigest()


def dataset_fingerprint(path: Path) -> dict[str, Any]:
    return {"path": path.name, "sha256": sha256_file(path), "bytes": path.stat().st_size}


def feature_schema_fingerprint(features: list[str], categories: dict[str, list[str]]) -> dict[str, Any]:
    """Hash the exact model input contract: feature names in order plus the category vocabulary."""
    payload = json.dumps({"features": list(features), "categories": categories}, sort_keys=True)
    return {
        "fingerprint": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
        "n_features": len(features),
        "features": list(features),
    }


def schema_from_frame(df: pd.DataFrame, features: list[str], categorical: list[str]) -> dict[str, Any]:
    categories = {c: sorted(df[c].astype(str).unique().tolist()) for c in categorical if c in df}
    return feature_schema_fingerprint(features, categories)


def split_fingerprint(df: pd.DataFrame, split_col: str = "split") -> dict[str, Any]:
    """Counts, group disjointness and a row-id hash per split (order-independent)."""
    out: dict[str, Any] = {"counts": {}, "row_ids_sha256": {}}
    groups_by_split: dict[str, set] = {}
    for name in ("train", "validation", "test"):
        sub = df[df[split_col] == name]
        out["counts"][name] = len(sub)
        ids = sorted(sub["row_id"].tolist()) if "row_id" in sub else []
        out["row_ids_sha256"][name] = hashlib.sha256(",".join(map(str, ids)).encode()).hexdigest()
        groups_by_split[name] = set(sub["itinerary_group_id"].astype(str)) if "itinerary_group_id" in sub else set()
    out["group_overlap"] = {
        "train_validation": len(groups_by_split["train"] & groups_by_split["validation"]),
        "train_test": len(groups_by_split["train"] & groups_by_split["test"]),
        "validation_test": len(groups_by_split["validation"] & groups_by_split["test"]),
    }
    out["groups_disjoint"] = sum(out["group_overlap"].values()) == 0
    return out
