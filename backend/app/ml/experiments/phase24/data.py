"""Dataset reconstruction and verification for Phase 24.

The Phase 2 pipeline's parquet export is unavailable in this environment (no `pyarrow`), so the
feature table and split are rebuilt **in memory by calling the original Phase 2 functions** —
`cleaning.clean_dataset`, `build_features.build_feature_dataset`, `leakage_checks.make_splits`. No
feature, split rule or seed is re-implemented here, and the result is checked against the documented
counts before any experiment is allowed to run.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from src.config import load_config
from src.data_processing import cleaning
from src.features.build_features import FEATURE_ALLOWLIST, TARGET_COLUMN, build_feature_dataset
from src.models.feature_spec import (
    CATEGORICAL_FEATURES,
    GROUP_KEY,
    MODEL_FEATURES,
    NUMERIC_FEATURES,
)
from src.validation import leakage_checks

from .config import (
    CACHE_DIR,
    DATASET_PATH,
    DATASET_SHA256,
    EXPECTED_FEATURES,
    EXPECTED_ROWS,
    EXPECTED_SPLIT,
    SEED,
    Phase24Error,
    ensure_dirs,
)
from .fingerprints import dataset_fingerprint, schema_from_frame, split_fingerprint

CACHE_FILE = CACHE_DIR / "prepared_phase24.joblib"
CACHE_META = CACHE_DIR / "prepared_phase24.json"


def _clean_and_split() -> tuple[pd.DataFrame, dict[str, Any]]:
    cfg = load_config()
    raw = pd.read_csv(DATASET_PATH)
    cleaned, log_df = cleaning.clean_dataset(raw, cfg)
    features, status = build_feature_dataset(cleaned)
    split_res = leakage_checks.make_splits(features, cfg)
    with_split = split_res["df"].reset_index(drop=True)
    audit = leakage_checks.audit(with_split, with_split)
    meta = {
        "raw_rows": len(raw),
        "cleaned_rows": len(cleaned),
        "rows_removed": int(len(raw) - len(cleaned)),
        "feature_rows": len(with_split),
        "feature_columns": int(with_split.shape[1]),
        "model_features": len(MODEL_FEATURES),
        "feature_allowlist_present": len(status["feature_allowlist"]),
        "split_strategy": split_res["strategy"],
        "split_protocol": split_res["protocol"],
        "transformation_steps": len(log_df),
        "leakage_failed": audit["failed"],
        "leakage_warned": audit["warned"],
        "seed": cfg["project"]["random_seed"],
    }
    return with_split, meta


def _verify(frames: dict[str, pd.DataFrame], meta: dict[str, Any],
            split_fp: dict[str, Any], schema_fp: dict[str, Any]) -> dict[str, Any]:
    problems: list[str] = []
    if meta["feature_rows"] != EXPECTED_ROWS:
        problems.append(f"row count {meta['feature_rows']} != documented {EXPECTED_ROWS}")
    for name, expected in EXPECTED_SPLIT.items():
        got = split_fp["counts"].get(name)
        if got != expected:
            problems.append(f"{name} rows {got} != documented {expected}")
    if meta["model_features"] != EXPECTED_FEATURES:
        problems.append(f"feature count {meta['model_features']} != documented {EXPECTED_FEATURES}")
    if not split_fp["groups_disjoint"]:
        problems.append(f"itinerary groups overlap across splits: {split_fp['group_overlap']}")
    if meta["leakage_failed"]:
        problems.append(f"Phase 2 leakage checks failed: {meta['leakage_failed']}")
    for name in ("train", "validation", "test"):
        if name not in frames:
            problems.append(f"missing split frame: {name}")
    return {"ok": not problems, "problems": problems, "schema": schema_fp}


def prepare(force: bool = False) -> dict[str, Any]:
    """Return the verified Phase 24 dataset bundle, rebuilding the cache when needed."""
    ensure_dirs()
    dataset_fp = dataset_fingerprint(DATASET_PATH)
    if dataset_fp["sha256"] != DATASET_SHA256:
        raise Phase24Error(
            f"dataset hash {dataset_fp['sha256']} does not match the approved manifest {DATASET_SHA256}"
        )

    if CACHE_FILE.exists() and CACHE_META.exists() and not force:
        meta = json.loads(CACHE_META.read_text(encoding="utf-8"))
        if meta.get("dataset_sha256") == dataset_fp["sha256"]:
            bundle = joblib.load(CACHE_FILE)
            bundle["cache_hit"] = True
            return bundle

    started = time.perf_counter()
    with_split, meta = _clean_and_split()
    schema_fp = schema_from_frame(with_split, MODEL_FEATURES, CATEGORICAL_FEATURES)
    split_fp = split_fingerprint(with_split)
    frames = {name: with_split[with_split["split"] == name].reset_index(drop=True)
              for name in ("train", "validation", "test")}
    verification = _verify(frames, meta, split_fp, schema_fp)

    bundle = {
        "frames": frames,
        "full": with_split[["row_id", GROUP_KEY, "split", TARGET_COLUMN]],
        "meta": meta,
        "dataset": dataset_fp,
        "split": split_fp,
        "schema": schema_fp,
        "verification": verification,
        "built_seconds": round(time.perf_counter() - started, 2),
        "features": {"numeric": NUMERIC_FEATURES, "categorical": CATEGORICAL_FEATURES,
                     "all": MODEL_FEATURES, "allowlist": FEATURE_ALLOWLIST},
        "cache_hit": False,
    }
    joblib.dump(bundle, CACHE_FILE, compress=3)
    CACHE_META.write_text(json.dumps({
        "dataset_sha256": dataset_fp["sha256"],
        "built_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "meta": meta,
        "split": split_fp,
        "schema": {"fingerprint": schema_fp["fingerprint"], "n_features": schema_fp["n_features"]},
        "verification": verification,
        "built_seconds": bundle["built_seconds"],
    }, indent=2), encoding="utf-8")
    return bundle


def is_cache_ready() -> bool:
    return CACHE_FILE.exists() and CACHE_META.exists()


def cache_path() -> Path:
    return CACHE_FILE


__all__ = ["SEED", "cache_path", "is_cache_ready", "prepare"]
