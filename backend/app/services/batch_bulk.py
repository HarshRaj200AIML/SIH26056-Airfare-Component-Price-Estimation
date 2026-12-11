"""Streaming bulk scoring for datasets with no row limit.

The interactive Phase 18 flow keeps a whole file in the API process and scores it one row at a time
(~30 ms per row), so it is bounded by design. This module is the unbounded counterpart: the CSV is
read in chunks, every chunk is validated with the *same* mapping and validation the interactive flow
uses, and the whole chunk is scored in one ``pipeline.predict`` call. Results are streamed to a CSV on
disk, so memory stays bounded no matter how large the input is.

Nothing here invents a limit: the only bound is disk space and the time it takes to score.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pandas as pd

from backend.app.core.config import Settings
from backend.app.core.exceptions import UnsupportedRequestError
from backend.app.services.batch_columns import detect_mapping
from backend.app.services.batch_parsing import BatchFileError, ParsedDataset
from backend.app.services.batch_validation import INVALID, validate_dataset
from src.data_processing.cleaning import LOW_COST_CARRIERS
from src.features import flight_features, route_features
from src.features.build_features import booking_window_features
from src.models.feature_spec import MODEL_FEATURES

OUTPUT_COLUMNS = [
    "row_number",
    "status",
    "predicted_fare",
    "interval_lower",
    "interval_upper",
    "airline",
    "source_city",
    "destination_city",
    "cabin",
    "days_left",
    "duration",
    "warnings",
    "issues",
]

ProgressHook = Callable[[dict[str, Any]], None]


def build_features(cleans: list[dict[str, Any]]) -> pd.DataFrame:
    """Vectorised twin of ``FarePredictor.build_features``: same builders, one whole chunk at once."""
    base = pd.DataFrame(
        [
            {
                "airline": clean["airline"],
                "class": clean["cabin"],
                "source_city": clean["source_city"],
                "destination_city": clean["destination_city"],
                "departure_time": clean["departure_slot"],
                "arrival_time": clean["arrival_slot"],
                "stops": clean["stops"],
                "duration": clean["duration"],
                "days_left": clean["days_left"],
            }
            for clean in cleans
        ]
    )
    window = booking_window_features(base["days_left"])
    window = window.drop(columns=[c for c in window.columns if c in base.columns])
    derived = [route_features.build(base), flight_features.build(base), window]
    derived = [d.drop(columns=[c for c in d.columns if c in base.columns]) for d in derived]
    feats = pd.concat([base, *derived], axis=1)
    feats["is_low_cost"] = feats["airline"].isin(LOW_COST_CARRIERS).astype(int)
    feats["airline_route"] = feats["airline"].astype(str) + "|" + feats["route"].astype(str)
    missing = [column for column in MODEL_FEATURES if column not in feats.columns]
    if missing:
        raise UnsupportedRequestError(f"Could not construct model features: {missing}")
    return feats[MODEL_FEATURES]


def score_chunk(predictor: Any, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Score every non-invalid row of one validated chunk in a single pipeline call."""
    cleans: list[dict[str, Any]] = []
    positions: list[int] = []
    for index, row in enumerate(rows):
        if row["status"] == INVALID or not row.get("payload"):
            continue
        try:
            clean, warnings = predictor.validate_payload(dict(row["payload"]))
        except Exception as exc:  # a single bad row must not lose the chunk
            row["status"] = "prediction_failed"
            row["issues"] = [
                *(row.get("issues") or []),
                {
                    "code": str(getattr(exc, "code", "PREDICTION_FAILED")),
                    "field": None,
                    "message": str(getattr(exc, "message", None) or exc),
                },
            ]
            continue
        row["_clean"] = clean
        row["_warnings"] = [*(row.get("warnings") or []), *warnings]
        cleans.append(clean)
        positions.append(index)

    if cleans:
        fares = predictor.pipeline.predict(build_features(cleans))
        route_ids = set(predictor.schema["categories"]["route_id"])
        conformal = predictor.conformal or {}
        widths = conformal.get("half_width_by_cabin", {})
        default_width = conformal.get("half_width_inr")
        for position, raw_fare in zip(positions, fares, strict=True):
            row = rows[position]
            clean = row["_clean"]
            fare = max(float(raw_fare), 1.0)
            if f"{clean['source_city']}-{clean['destination_city']}" not in route_ids:
                row["_warnings"].append("ROUTE_UNSEEN_IN_TRAINING")
            width = widths.get(clean["cabin"], default_width) if conformal else None
            row.update(
                {
                    "status": "predicted",
                    "predicted_fare": round(fare, 2),
                    "interval_lower": round(max(fare - float(width), 1.0), 2) if width else None,
                    "interval_upper": round(fare + float(width), 2) if width else None,
                    "warnings": row["_warnings"],
                }
            )

    output: list[dict[str, Any]] = []
    for row in rows:
        payload = row.get("payload") or {}
        output.append(
            {
                "row_number": row["row_number"],
                "status": row["status"],
                "predicted_fare": row.get("predicted_fare"),
                "interval_lower": row.get("interval_lower"),
                "interval_upper": row.get("interval_upper"),
                "airline": payload.get("airline"),
                "source_city": payload.get("source_city"),
                "destination_city": payload.get("destination_city"),
                "cabin": payload.get("cabin"),
                "days_left": payload.get("days_left"),
                "duration": payload.get("duration"),
                "warnings": "; ".join(row.get("warnings") or []),
                "issues": "; ".join(
                    f"{(issue.get('code') or '')}: {issue.get('message') or ''}"
                    for issue in (row.get("issues") or [])
                ),
            }
        )
    return output


def score_csv(
    source: Path,
    target: Path,
    settings: Settings,
    predictor: Any,
    *,
    chunk_size: int = 50_000,
    on_progress: ProgressHook | None = None,
) -> dict[str, Any]:
    """Validate and score a whole CSV, writing one results row per input row to ``target``."""
    started = time.perf_counter()
    totals = {"rows_total": 0, "predicted_rows": 0, "invalid_rows": 0, "failed_rows": 0}
    error_counts: dict[str, int] = {}
    warnings: list[str] = []
    fare_total = 0.0
    fare_min: float | None = None
    fare_max: float | None = None
    header: list[str] | None = None
    mapping = None
    first_write = True

    try:
        reader = pd.read_csv(
            source,
            chunksize=chunk_size,
            dtype=str,
            keep_default_na=False,
            skipinitialspace=True,
        )
    except pd.errors.EmptyDataError as exc:
        raise BatchFileError("EMPTY_FILE", "The file is empty.") from exc

    for chunk in reader:
        if header is None:
            header = [str(column) for column in chunk.columns]
            if not header or all(not name.strip() for name in header):
                raise BatchFileError(
                    "MISSING_HEADERS",
                    "The first row is empty: the file must start with a header row naming the columns.",
                )
            if not str(header[0]).strip():
                chunk = chunk.rename(columns={header[0]: "Unnamed: 1"})
                header[0] = "Unnamed: 1"
                warnings.append(
                    "Column 1 had no header, so it was kept as 'Unnamed: 1' and is not used as a "
                    "model input."
                )
            mapping = detect_mapping(header)
        raw_rows = chunk.values.tolist()
        dataset = ParsedDataset(
            filename=source.name,
            file_format="csv",
            size_bytes=0,
            encoding="utf-8",
            sheet_name=None,
            headers=header,
            rows=raw_rows,
        )
        validated = validate_dataset(
            dataset, mapping.mapping, mapping.conversions, predictor, settings
        )
        scored = score_chunk(predictor, validated)

        pd.DataFrame(scored, columns=OUTPUT_COLUMNS).to_csv(
            target, mode="w" if first_write else "a", header=first_write, index=False
        )
        first_write = False

        totals["rows_total"] += len(scored)
        for row in scored:
            totals["predicted_rows"] += 1 if row["status"] == "predicted" else 0
            totals["invalid_rows"] += 1 if row["status"] == INVALID else 0
            totals["failed_rows"] += 1 if row["status"] == "prediction_failed" else 0
            for part in str(row["issues"]).split("; "):
                code = part.split(":", 1)[0].strip()
                if code:
                    error_counts[code] = error_counts.get(code, 0) + 1
            fare = row["predicted_fare"]
            if fare is not None:
                fare_total += float(fare)
                fare_min = float(fare) if fare_min is None else min(fare_min, float(fare))
                fare_max = float(fare) if fare_max is None else max(fare_max, float(fare))
        if on_progress is not None:
            on_progress({**totals, "elapsed_seconds": round(time.perf_counter() - started, 2)})

    if header is None or totals["rows_total"] == 0:
        raise BatchFileError(
            "NO_DATA_ROWS", "The file has a header row but no data rows to predict."
        )

    predicted = totals["predicted_rows"]
    return {
        **totals,
        "mean_fare": round(fare_total / predicted, 2) if predicted else None,
        "min_fare": round(fare_min, 2) if fare_min is not None else None,
        "max_fare": round(fare_max, 2) if fare_max is not None else None,
        "error_counts": error_counts,
        "file_warnings": warnings,
        "duration_seconds": round(time.perf_counter() - started, 2),
        "columns": list(header),
    }


__all__ = ["OUTPUT_COLUMNS", "build_features", "score_chunk", "score_csv"]
