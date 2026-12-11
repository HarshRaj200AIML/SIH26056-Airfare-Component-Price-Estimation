"""Column detection for uploaded datasets.

The only inputs that exist are the ones the Phase 3 predictor already accepts. Aliases are short,
explicit and documented in ``docs/phase_18/03_DATA_VALIDATION_ENGINE.md``; anything else is reported
as an extra column instead of being guessed into a model feature. A real fare column is never mapped
into the model: it is kept aside, and only used for an explicitly requested evaluation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

#: Canonical inputs, in the order the API documents them.
MODEL_INPUTS: tuple[str, ...] = (
    "airline",
    "source_city",
    "destination_city",
    "duration",
    "stops",
    "days_left",
    "cabin",
)

#: Defaulted by the predictor when absent, so they stay optional here too.
OPTIONAL_INPUTS: tuple[str, ...] = ("departure_slot", "arrival_slot")

ALL_INPUTS: tuple[str, ...] = MODEL_INPUTS + OPTIONAL_INPUTS

#: The subset a row cannot omit — identical to ``FarePredictor``'s ``REQUIRED`` list.
REQUIRED_FIELDS: frozenset[str] = frozenset(MODEL_INPUTS)

#: Documented aliases. Order matters: the earlier alias wins when several match.
ALIASES: dict[str, tuple[str, ...]] = {
    "airline": ("airline", "carrier", "airline_name", "flight_airline"),
    "source_city": ("source_city", "source", "origin", "origin_city", "from_city", "from"),
    "destination_city": (
        "destination_city",
        "destination",
        "destination_airport_city",
        "to_city",
        "to",
    ),
    "duration": (
        "duration",
        "duration_hours",
        "duration_hrs",
        "flight_duration",
        "duration_minutes",
        "duration_in_minutes",
        "flight_duration_minutes",
    ),
    "stops": ("stops", "stop", "stops_count", "number_of_stops", "num_stops", "total_stops"),
    "days_left": (
        "days_left",
        "days_before_departure",
        "days_to_departure",
        "booking_window",
        "days_until_departure",
    ),
    "cabin": ("cabin", "class", "cabin_class", "fare_class", "travel_class"),
    "departure_slot": ("departure_slot", "departure_time", "dep_time", "departure_period"),
    "arrival_slot": ("arrival_slot", "arrival_time", "arr_time", "arrival_period"),
}

#: Columns expressed in minutes; divided by 60 so the payload stays in hours.
MINUTE_COLUMNS: frozenset[str] = frozenset(
    {"duration_minutes", "duration_in_minutes", "flight_duration_minutes"}
)

#: Columns holding an observed fare. Never a model input.
FARE_COLUMNS: frozenset[str] = frozenset(
    {
        "actual_fare",
        "fare",
        "price",
        "actual_price",
        "ticket_price",
        "true_fare",
        "target",
        "target_price",
        "observed_fare",
    }
)


def normalise_header(value: Any) -> str:
    """Lower-case, trim and collapse anything that is not alphanumeric into ``_``."""
    text = str(value or "").replace("\ufeff", "").strip().lower()
    return re.sub(r"[^a-z0-9]+", "_", text).strip("_")


@dataclass(frozen=True)
class MappingResult:
    mapping: dict[str, str | None]
    detected: list[str]
    missing: list[str]
    extra: list[str]
    ignored_columns: list[str]
    conversions: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    actual_fare_column: str | None = None

    def as_report(self) -> dict[str, Any]:
        return {
            "mapping": self.mapping,
            "detected": self.detected,
            "missing": self.missing,
            "extra": self.extra,
            "ignored_columns": self.ignored_columns,
            "conversions": self.conversions,
            "warnings": self.warnings,
            "actual_fare_column": self.actual_fare_column,
        }


def detect_mapping(headers: list[str]) -> MappingResult:
    """Match headers to model inputs using canonical names first, then documented aliases."""
    by_normalised: dict[str, str] = {}
    duplicates: list[str] = []
    for header in headers:
        key = normalise_header(header)
        if not key:
            continue
        if key in by_normalised:
            duplicates.append(header)
            continue
        by_normalised[key] = header

    mapping: dict[str, str | None] = {}
    conversions: list[str] = []
    warnings: list[str] = []
    used: set[str] = set()

    for input_field in ALL_INPUTS:
        match: str | None = None
        for candidate in ALIASES[input_field]:
            header = by_normalised.get(candidate)
            if header is not None and header not in used:
                match = header
                if candidate in MINUTE_COLUMNS:
                    conversions.append(input_field)
                break
        mapping[input_field] = match
        if match is not None:
            used.add(match)

    ignored = [
        header
        for header in headers
        if normalise_header(header) in FARE_COLUMNS and header not in used
    ]
    extra = [header for header in headers if header not in used and header not in ignored]

    if duplicates:
        warnings.append(
            "Headers collapse to the same name after normalisation and were ignored: "
            + ", ".join(duplicates)
        )
    if len(ignored) > 1:
        warnings.append(
            "More than one fare-like column was found; "
            f"{ignored[0]!r} is used for evaluation and the rest are ignored."
        )
    if conversions:
        warnings.append(
            "duration was read from a minutes column and converted to hours for the model."
        )

    detected = [field_name for field_name, column in mapping.items() if column]
    missing = [field_name for field_name in MODEL_INPUTS if not mapping.get(field_name)]

    return MappingResult(
        mapping=mapping,
        detected=detected,
        missing=missing,
        extra=extra,
        ignored_columns=ignored,
        conversions=conversions,
        warnings=warnings,
        actual_fare_column=ignored[0] if ignored else None,
    )


def apply_mapping_override(
    headers: list[str], override: dict[str, str], base: MappingResult
) -> MappingResult:
    """Replace some matches with user-chosen headers, rejecting unknown fields or columns."""
    mapping = dict(base.mapping)
    conversions = list(base.conversions)
    warnings = list(base.warnings)

    for input_field, column in override.items():
        if input_field not in ALL_INPUTS:
            raise ValueError(f"unknown input field {input_field!r}")
        if column not in headers:
            raise ValueError(f"column {column!r} is not present in the uploaded file")
        if normalise_header(column) in FARE_COLUMNS:
            raise ValueError(
                f"column {column!r} holds an observed fare and cannot be used as a model input"
            )
        mapping[input_field] = column
        if normalise_header(column) in MINUTE_COLUMNS and input_field == "duration":
            if input_field not in conversions:
                conversions.append(input_field)
        elif input_field in conversions:
            conversions.remove(input_field)

    # A header cannot feed two inputs.
    seen: dict[str, str] = {}
    for input_field, column in mapping.items():
        if not column:
            continue
        if column in seen:
            raise ValueError(
                f"column {column!r} is mapped to both {seen[column]!r} and {input_field!r}"
            )
        seen[column] = input_field

    used = set(seen)
    ignored = [
        header
        for header in headers
        if normalise_header(header) in FARE_COLUMNS and header not in used
    ]
    extra = [header for header in headers if header not in used and header not in ignored]
    detected = [input_field for input_field, column in mapping.items() if column]
    missing = [input_field for input_field in MODEL_INPUTS if not mapping.get(input_field)]

    return MappingResult(
        mapping=mapping,
        detected=detected,
        missing=missing,
        extra=extra,
        ignored_columns=ignored,
        conversions=conversions,
        warnings=warnings,
        actual_fare_column=ignored[0] if ignored else None,
    )


def template_header() -> list[str]:
    """The canonical template columns: the same names ``/api/v1/predict`` accepts."""
    return list(MODEL_INPUTS) + list(OPTIONAL_INPUTS)


def template_rows(predictor: Any) -> list[list[Any]]:
    """Two illustrative rows built from the loaded model's own categories, never invented values."""
    schema = predictor.schema
    categories = schema["categories"]
    airlines = list(categories["airline"])
    cities = list(categories["source_city"])
    cabins = list(categories["class"])
    slots = list(categories["departure_slot"])
    support = schema["numeric_support"]["duration_minutes"]

    def row(airline: str, cabin: str, days_left: int) -> list[Any]:
        return [
            airline,
            cities[0],
            cities[1],
            round((support["min"] + support["max"]) / 2 / 60, 2),
            "zero",
            days_left,
            cabin,
            slots[0],
            slots[0],
        ]

    return [row(airlines[0], cabins[0], 15), row(airlines[0], cabins[-1], 30)]
