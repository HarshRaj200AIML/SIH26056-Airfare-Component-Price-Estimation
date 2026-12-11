"""Row-level validation for an uploaded dataset.

The rules are not re-implemented here: every row is handed to
``FarePredictor.validate_payload``, the same function a single ``/predict`` request goes through. That
is what keeps a batch row and a live request from disagreeing about what is valid. This module only
adds the file-shaped concerns the predictor does not have: blank cells, NaN/infinity spellings, a
minutes-to-hours conversion and human-readable warning text.
"""

from __future__ import annotations

import math
from typing import Any

from backend.app.core.config import Settings
from backend.app.core.logging import get_logger
from backend.app.services.batch_columns import REQUIRED_FIELDS, normalise_header
from backend.app.services.batch_parsing import ParsedDataset

log = get_logger("batch")

VALID = "valid"
WARNING = "warning"
INVALID = "invalid"

#: Spellings people actually put in a spreadsheet, mapped to the predictor's stop labels.
STOP_ALIASES: dict[str, str] = {
    "non-stop": "zero",
    "non stop": "zero",
    "nonstop": "zero",
    "direct": "zero",
    "direct flight": "zero",
    "0": "zero",
    "zero": "zero",
    "1": "one",
    "one": "one",
    "1 stop": "one",
    "one stop": "one",
    "2": "two_or_more",
    "2+": "two_or_more",
    "2 stops": "two_or_more",
    "two or more": "two_or_more",
    "two_or_more": "two_or_more",
    "2+ stops": "two_or_more",
}

NON_FINITE = {"nan", "na", "n/a", "inf", "+inf", "-inf", "infinity", "-infinity", "none", "null"}

WARNING_TEXT: dict[str, str] = {
    "ROUTE_UNSEEN_IN_TRAINING": (
        "This origin–destination combination is unseen in training; the estimate carries lower "
        "confidence."
    ),
    "DEPARTURE_SLOT_DEFAULTED": "departure_slot was not supplied, so the model default was used.",
    "ARRIVAL_SLOT_DEFAULTED": "arrival_slot was not supplied, so the model default was used.",
}


def friendly_warning(raw: str) -> str:
    code, _, detail = raw.partition(" ")
    if code in {"DEPARTURE_SLOT_DEFAULTED", "ARRIVAL_SLOT_DEFAULTED"} and detail:
        return f"{WARNING_TEXT[code]} (used {detail.strip()})"
    return WARNING_TEXT.get(code, raw.replace("_", " ").capitalize())


def _raw_inputs(
    dataset: ParsedDataset, mapping: dict[str, str | None], index: int
) -> dict[str, str]:
    values: dict[str, str] = {}
    for input_field, column in mapping.items():
        if not column or column not in dataset.headers:
            continue
        values[input_field] = str(dataset.rows[index][dataset.headers.index(column)]).strip()
    return values


def _issue(code: str, message: str, field_name: str | None = None) -> dict[str, Any]:
    return {"code": code, "field": field_name, "message": message}


def _build_payload(
    raw: dict[str, str], conversions: set[str]
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Turn mapped cell strings into the payload shape the predictor accepts."""
    payload: dict[str, Any] = {}
    issues: list[dict[str, Any]] = []

    for input_field in ("airline", "source_city", "destination_city", "cabin"):
        if input_field in raw:
            payload[input_field] = raw[input_field]

    for slot in ("departure_slot", "arrival_slot"):
        if raw.get(slot):
            payload[slot] = raw[slot]

    if "duration" in raw:
        text = raw["duration"]
        lowered = text.lower()
        if lowered in NON_FINITE:
            issues.append(
                _issue("INVALID_NUMBER", f"duration={text!r} is not a finite number.", "duration")
            )
        else:
            try:
                hours = float(text)
            except ValueError:
                issues.append(
                    _issue("INVALID_NUMBER", f"duration={text!r} is not a number of hours.", "duration")
                )
            else:
                if not math.isfinite(hours):
                    issues.append(
                        _issue(
                            "INVALID_NUMBER", "duration must be a finite number of hours.", "duration"
                        )
                    )
                else:
                    if "duration" in conversions:
                        hours = hours / 60.0
                    payload["duration"] = hours
        if not text:
            issues.append(_issue("MISSING_FIELD", "duration is required.", "duration"))

    if "days_left" in raw:
        text = raw["days_left"]
        if text.lower() in NON_FINITE:
            issues.append(
                _issue("INVALID_NUMBER", f"days_left={text!r} is not an integer.", "days_left")
            )
        elif text:
            payload["days_left"] = text

    if "stops" in raw:
        text = raw["stops"]
        if text:
            payload["stops"] = STOP_ALIASES.get(text.strip().lower(), text.strip())

    return payload, issues


def validate_dataset(
    dataset: ParsedDataset,
    mapping: dict[str, str | None],
    conversions: list[str],
    predictor: Any,
    settings: Settings,
) -> list[dict[str, Any]]:
    """Classify every data row as valid, warning or invalid, with reasons, in file order."""
    compiled: set[str] = set(conversions)
    # Ignore a mapping that points at a header the file does not actually contain.
    mapping = {
        field_name: (column if column in dataset.headers else None)
        for field_name, column in mapping.items()
    }
    rows: list[dict[str, Any]] = []

    for index in range(len(dataset.rows)):
        raw = _raw_inputs(dataset, mapping, index)
        issues: list[dict[str, Any]] = []
        warnings: list[str] = []

        missing_columns = [
            field_name
            for field_name, column in mapping.items()
            if column is None and field_name in REQUIRED_FIELDS
        ]
        if missing_columns:
            issues.append(
                _issue(
                    "MISSING_COLUMN",
                    "Required column(s) not present in the file: " + ", ".join(missing_columns),
                    None,
                )
            )

        # Only required cells are a problem: a blank optional slot is defaulted by the model.
        empty_fields = [
            field_name
            for field_name, value in raw.items()
            if not value and field_name in REQUIRED_FIELDS
        ]
        if empty_fields and not issues:
            issues.append(
                _issue(
                    "MISSING_FIELD",
                    "Missing required value(s): " + ", ".join(sorted(empty_fields)),
                    empty_fields[0],
                )
            )

        payload: dict[str, Any] = {}
        if not issues:
            payload, payload_issues = _build_payload(raw, compiled)
            issues.extend(payload_issues)

        if not issues:
            try:
                _clean, predictor_warnings = predictor.validate_payload(payload)
                warnings = [friendly_warning(code) for code in predictor_warnings]
            except Exception as exc:  # PredictionError and anything the predictor rejects
                code = getattr(exc, "code", "INVALID_ROW")
                details = getattr(exc, "details", {}) or {}
                field_name = details.get("field")
                issues.append(
                    _issue(
                        str(code),
                        str(getattr(exc, "message", None) or exc),
                        str(field_name) if field_name else None,
                    )
                )

        if issues:
            status = INVALID
        elif warnings:
            status = WARNING
        else:
            status = VALID

        rows.append(
            {
                "row_number": index + 1,
                "source_row": index + 2,  # header occupies file row 1
                "status": status,
                "inputs": raw,
                "payload": payload,
                "issues": issues,
                "warnings": warnings,
                "predicted_fare": None,
                "interval_lower": None,
                "interval_upper": None,
                "model_version": None,
                "actual_fare": None,
                "error_pct": None,
            }
        )

    log.info(
        "batch_validated rows=%s valid=%s warning=%s invalid=%s",
        len(rows),
        sum(1 for row in rows if row["status"] == VALID),
        sum(1 for row in rows if row["status"] == WARNING),
        sum(1 for row in rows if row["status"] == INVALID),
    )
    return rows


def summarise(rows: list[dict[str, Any]], blank_rows: int = 0) -> dict[str, Any]:
    error_counts: dict[str, int] = {}
    for row in rows:
        for issue in row["issues"]:
            error_counts[issue["code"]] = error_counts.get(issue["code"], 0) + 1

    valid = sum(1 for row in rows if row["status"] == VALID)
    warning = sum(1 for row in rows if row["status"] == WARNING)
    invalid = sum(1 for row in rows if row["status"] == INVALID)
    return {
        "total_rows": len(rows),
        "blank_rows": blank_rows,
        "valid_rows": valid,
        "warning_rows": warning,
        "invalid_rows": invalid,
        "error_counts": dict(sorted(error_counts.items())),
    }


def actual_fare_value(text: str | None) -> float | None:
    """Read an observed fare for optional evaluation; never used as a model feature."""
    if not text:
        return None
    if normalise_header(text) in {"nan", "null", "none"}:
        return None
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(value) or value <= 0:
        return None
    return round(value, 2)


__all__ = [
    "INVALID",
    "VALID",
    "WARNING",
    "actual_fare_value",
    "friendly_warning",
    "summarise",
    "validate_dataset",
]
