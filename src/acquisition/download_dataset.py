"""Dataset acquisition: fetch to data/external, verify integrity, promote to an immutable raw copy.

Design rules (Phase 2 brief):
  * the canonical source is Kaggle; download requires credentials, so a public mirror is used and
    the mirror URL is recorded alongside the canonical URL;
  * raw files are written once and never overwritten (``--force`` required to replace);
  * nothing here fabricates rows: if the download fails, it fails loudly.

CLI
---
python -m src.acquisition.download_dataset --url <mirror-url> --name <file-name>
python -m src.acquisition.download_dataset --verify
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

from src.config import get_logger, load_config, path_of, read_json, write_json

log = get_logger("acquisition")

CHUNK = 1 << 20


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(url: str, dest: Path, timeout: int = 240) -> Path:
    """Stream a URL to ``dest``. Refuses to overwrite an existing file."""
    if dest.exists():
        raise FileExistsError(f"{dest} already exists; raw copies are immutable (use --force)")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    log.info("GET %s", url)
    with requests.get(url, stream=True, timeout=timeout) as resp:
        resp.raise_for_status()
        with open(tmp, "wb") as fh:
            for chunk in resp.iter_content(CHUNK):
                if chunk:
                    fh.write(chunk)
    tmp.replace(dest)
    log.info("saved %s (%d bytes)", dest, dest.stat().st_size)
    return dest


def count_rows(path: Path) -> int:
    """Row count excluding the header, counted without loading the file into memory."""
    import pandas as pd

    return int(len(pd.read_csv(path, usecols=[0])))


def acquire(url: str, name: str, force: bool = False) -> Path:
    cfg = load_config()
    dest = path_of(cfg, "raw_dir") / name
    if dest.exists() and not force:
        log.info("raw copy already present: %s", dest)
        return dest
    if dest.exists() and force:
        dest.unlink()
    staged = path_of(cfg, "external_dir") / name
    if staged.exists():
        staged.unlink()
    download(url, staged)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(staged, dest)
    log.info("promoted to immutable raw copy: %s", dest)
    return dest


def verify_manifest() -> bool:
    """Recompute the raw file's SHA-256 and compare it with the manifest."""
    cfg = load_config()
    manifest_path = path_of(cfg, "manifests_dir") / "dataset_manifest.json"
    if not manifest_path.exists():
        log.error("manifest missing: %s", manifest_path)
        return False
    manifest = read_json(manifest_path)
    raw = path_of(cfg, "raw_dir") / manifest["file_name"]
    if not raw.exists():
        log.error("raw file missing: %s", raw)
        return False
    actual = sha256_of(raw)
    ok = actual == manifest["sha256"]
    log.info("sha256 %s (%s)", actual, "MATCH" if ok else "MISMATCH")
    if not ok:
        log.error("manifest sha256=%s", manifest["sha256"])
    return ok


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Acquire the Phase 2 corpus")
    parser.add_argument("--url")
    parser.add_argument("--name")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args(argv)

    if args.verify:
        return 0 if verify_manifest() else 1
    if not args.url or not args.name:
        parser.error("--url and --name are required unless --verify is used")

    path = acquire(args.url, args.name, force=args.force)
    print(f"acquired={path} sha256={sha256_of(path)} size={path.stat().st_size}")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
