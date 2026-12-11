"""Reference distributions read from the verified Phase 2/3 corpus.

Bootstrap for the Phase 12–15 capabilities that need *context-specific* baselines rather than another
model call:

* the median duration of a supported directional route (used by the route optimizer, so no duration
  is invented for an itinerary);
* the fare distribution of a route + cabin (+ airline) group (used by anomaly detection, so a
  Business fare is never compared with an Economy one).

Everything is derived from ``data/raw/kaggle_flight_price_prediction_2022.csv`` — the same 300,153
verified observations the model was trained on — and cached once per process. The loader is
read-only and never writes to the corpus, a database or an artefact.

If the file is missing, every lookup returns ``None`` and the caller must answer
``insufficient_evidence`` instead of guessing.
"""

from __future__ import annotations

import math
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from backend.app.core.config import Settings
from backend.app.core.logging import get_logger

log = get_logger("reference")

trusted_columns = (
    "airline",
    "source_city",
    "destination_city",
    "class",
    "duration",
    "days_left",
    "price",
)

#: Groups smaller than this cannot support a robust baseline; the caller degrades instead.
MIN_REFERENCE_N = 30


@dataclass(frozen=True)
class Distribution:
    """Robust summary of one reference group, in INR."""

    group: str
    n: int
    median: float
    mad: float
    p10: float
    p90: float
    mean: float

    @property
    def sufficient(self) -> bool:
        return self.n >= MIN_REFERENCE_N and self.median > 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "reference_group": self.group,
            "sample_size": self.n,
            "median_inr": round(self.median, 2),
            "mad_inr": round(self.mad, 2),
            "p10_inr": round(self.p10, 2),
            "p90_inr": round(self.p90, 2),
            "mean_inr": round(self.mean, 2),
        }


_cache_lock = threading.Lock()
_cache: dict[str, "_Corpus | None"] = {}


class _Corpus:
    """Loaded corpus plus the two derived lookup tables the services need."""

    def __init__(self, frame: Any):
        import numpy as np

        self._np = np
        self._frame = frame
        prices = frame["price"].astype(float)
        self._distributions: dict[tuple[str, str, str, str | None], Distribution] = {}

        # --- route durations (real observed scheduled durations) ------------------------------
        self._route_duration: dict[tuple[str, str], float] = {}
        self._route_rows: dict[tuple[str, str], int] = {}
        for (source, destination), block in frame.groupby(["source_city", "destination_city"]):
            durations = block["duration"].astype(float)
            self._route_duration[(source, destination)] = round(float(durations.median()), 2)
            self._route_rows[(source, destination)] = int(len(block))

        # --- fare distributions ---------------------------------------------------------------
        self._groups: dict[tuple[str, str, str, str | None], Any] = {}
        for key_columns in (
            ("source_city", "destination_city", "class", "airline"),
            ("source_city", "destination_city", "class"),
            ("class",),
        ):
            for keys, block in frame.groupby(list(key_columns)):
                keys = keys if isinstance(keys, tuple) else (keys,)
                values = dict(zip(key_columns, keys, strict=True))
                group = _group_label(
                    values.get("source_city"),
                    values.get("destination_city"),
                    values["class"],
                    values.get("airline"),
                )
                prices_block = block["price"].astype(float)
                median = float(prices_block.median())
                mad = float((prices_block - median).abs().median())
                self._groups[
                    (
                        values.get("source_city") or "",
                        values.get("destination_city") or "",
                        values["class"],
                        values.get("airline"),
                    )
                ] = Distribution(
                    group=group,
                    n=int(len(prices_block)),
                    median=median,
                    mad=mad,
                    p10=float(prices_block.quantile(0.10)),
                    p90=float(prices_block.quantile(0.90)),
                    mean=float(prices_block.mean()),
                )
        self.rows = int(len(prices))

    # ------------------------------------------------------------------ lookups
    def route_duration(self, source: str, destination: str) -> float | None:
        return self._route_duration.get((source, destination))

    def route_rows(self, source: str, destination: str) -> int:
        return self._route_rows.get((source, destination), 0)

    def supported_routes(self) -> list[tuple[str, str]]:
        return sorted(self._route_duration)

    def distribution(
        self, source: str, destination: str, cabin: str, airline: str | None = None
    ) -> Distribution | None:
        """Most specific group with enough rows, then progressively broader ones."""
        candidates: list[tuple[str, str, str, str | None]] = []
        if airline:
            candidates.append((source, destination, cabin, airline))
        candidates.append((source, destination, cabin, None))
        candidates.append(("", "", cabin, None))
        for key in candidates:
            stats = self._groups.get(key)
            if stats is not None and stats.sufficient:
                return stats
        # Last resort: return the broadest group so the caller can report a sample size and say
        # insufficient, rather than pretending no data exists.
        return self._groups.get(("", "", cabin, None))


def _group_label(
    source: str | None, destination: str | None, cabin: str, airline: str | None
) -> str:
    parts = []
    if source and destination:
        parts.append(f"{source}→{destination}")
    if airline:
        parts.append(airline)
    parts.append(cabin)
    return " · ".join(parts)


def _resolve_dataset_path(settings: Settings) -> Path:
    configured = getattr(settings, "reference_dataset_path", None)
    if configured:
        return Path(configured)
    return settings.model_dir.parents[1] / "data" / "raw" / "kaggle_flight_price_prediction_2022.csv"


def _load(path: Path) -> _Corpus | None:
    if not path.exists():
        log.warning("reference_corpus_missing path=%s", path)
        return None
    try:
        import pandas as pd

        frame = pd.read_csv(path, usecols=list(trusted_columns))
        frame = frame.dropna(subset=["source_city", "destination_city", "class", "price"])
        frame = frame[frame["price"] > 0]
        return _Corpus(frame)
    except Exception as exc:  # the corpus is optional context, never a hard dependency
        log.warning("reference_corpus_load_failed error=%s", type(exc).__name__)
        return None


def corpus(settings: Settings) -> _Corpus | None:
    """Process-wide, lazily loaded corpus (one 24 MB read, then dictionary lookups)."""
    path = _resolve_dataset_path(settings)
    key = str(path)
    if key in _cache:
        return _cache[key]
    with _cache_lock:
        if key not in _cache:
            _cache[key] = _load(path)
        return _cache[key]


def reset_cache() -> None:
    """Test hook: forget the loaded corpus."""
    with _cache_lock:
        _cache.clear()


def robust_z(value: float, median: float, mad: float, mean: float = 0.0) -> float:
    """Modified z-score (Iglewicz–Hoaglin): 0.6745 · (x − median) / MAD.

    MAD is the median absolute deviation, which is far less sensitive to the very outliers being
    scored than a standard deviation. When MAD collapses to zero (a heavily repeated fare), the
    caller passes the group's mean only for logging — the score is then undefined, not infinite.
    """
    if mad and mad > 0 and math.isfinite(mad):
        return 0.6745 * (value - median) / mad
    return float("nan")
