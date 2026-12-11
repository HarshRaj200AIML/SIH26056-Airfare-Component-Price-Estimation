"""Normalisation of uploaded cells into canonical fare-observation values.

Everything here is *conversion*, not judgement: a value that cannot be converted is returned as
``None`` with a recorded issue, and the data-quality engine decides whether that rejects the row.
The four timestamps are parsed independently and never substituted for each other.
"""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from backend.app.services.batch_columns import normalise_header

#: Canonical observation columns, in the order the API documents them.
CANONICAL_FIELDS: tuple[str, ...] = (
    "source_provider",
    "source_reference",
    "origin",
    "destination",
    "airline",
    "cabin_class",
    "observed_fare",
    "currency",
    "observation_timestamp_utc",
    "collection_timestamp_utc",
    "departure_datetime_utc",
    "booking_datetime_utc",
    "stops",
    "flight_duration_hours",
)

#: A row cannot be stored without these.
REQUIRED_FIELDS: frozenset[str] = frozenset(
    {
        "origin",
        "destination",
        "airline",
        "cabin_class",
        "observed_fare",
        "currency",
        "observation_timestamp_utc",
    }
)

#: Documented header aliases. Earlier aliases win when several match the same column.
ALIASES: dict[str, tuple[str, ...]] = {
    "source_provider": ("source_provider", "provider", "fare_source", "data_source"),
    "source_reference": (
        "source_reference",
        "provider_reference",
        "reference",
        "record_id",
        "offer_id",
    ),
    "origin": ("origin", "source_city", "from_city", "from", "departure_city"),
    "destination": ("destination", "destination_city", "to_city", "to", "arrival_city"),
    "airline": ("airline", "carrier", "airline_name", "flight_airline"),
    "cabin_class": ("cabin_class", "cabin", "class", "cabin_type", "fare_class"),
    "observed_fare": (
        "observed_fare",
        "fare",
        "price",
        "total_fare",
        "amount",
        "fare_inr",
        "observed_price",
    ),
    "currency": ("currency", "currency_code", "fare_currency"),
    "observation_timestamp_utc": (
        "observation_timestamp_utc",
        "observation_timestamp",
        "observed_at",
        "seen_at",
        "quoted_at",
        "timestamp",
    ),
    "collection_timestamp_utc": (
        "collection_timestamp_utc",
        "collection_timestamp",
        "collected_at",
        "ingested_at",
    ),
    "departure_datetime_utc": (
        "departure_datetime_utc",
        "departure_datetime",
        "departure_date",
        "departure",
        "departure_time",
    ),
    "booking_datetime_utc": (
        "booking_datetime_utc",
        "booking_datetime",
        "booking_date",
        "booked_at",
        "purchase_date",
    ),
    "stops": ("stops", "stop", "number_of_stops", "num_stops", "total_stops"),
    "flight_duration_hours": (
        "flight_duration_hours",
        "flight_duration",
        "duration",
        "duration_hours",
        "duration_minutes",
        "duration_in_minutes",
    ),
}

#: Minutes-based duration headers need a division, and the conversion is recorded, not hidden.
MINUTES_HEADERS: frozenset[str] = frozenset(
    {"duration_minutes", "duration_in_minutes", "flight_duration_minutes"}
)

SUPPORTED_CURRENCIES: frozenset[str] = frozenset(
    {"INR", "USD", "EUR", "GBP", "AED", "SGD", "QAR", "THB", "MYR", "LKR", "NPR", "BDT"}
)

CABIN_ALIASES: dict[str, str] = {
    "economy": "Economy",
    "eco": "Economy",
    "y": "Economy",
    "coach": "Economy",
    "main": "Economy",
    "business": "Business",
    "biz": "Business",
    "j": "Business",
    "c": "Business",
    "premium economy": "Economy",
    "premium_economy": "Economy",
}

STOP_ALIASES: dict[str, int] = {
    "0": 0,
    "zero": 0,
    "non-stop": 0,
    "non stop": 0,
    "nonstop": 0,
    "direct": 0,
    "1": 1,
    "one": 1,
    "1 stop": 1,
    "2": 2,
    "two": 2,
    "2+": 2,
    "two_or_more": 2,
    "2 stops": 2,
    "3": 3,
    "3+": 3,
}

_NUMBER = re.compile(r"^-?\d+(?:\.\d+)?$")
_EPOCH_SECONDS = re.compile(r"^\d{10}$")
_EPOCH_MILLIS = re.compile(r"^\d{13}$")
_CURRENCY_SYMBOLS = str.maketrans({",": "", "₹": "", "$": "", "€": "", "£": "", " ": ""})
_TIME_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M:%S",
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%Y/%m/%d",
)
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")


def issue(severity: str, code: str, message: str, field_name: str | None = None) -> dict[str, Any]:
    return {"severity": severity, "code": code, "field": field_name, "message": message}


@dataclass
class Candidate:
    """One normalised row, before quality assessment."""

    row_number: int
    source_row: int
    source_provider: str
    source_reference: str | None
    origin: str
    destination: str
    airline: str
    cabin_class: str
    observed_fare: Decimal | None
    currency: str
    observation_timestamp_utc: datetime | None
    collection_timestamp_utc: datetime
    departure_datetime_utc: datetime | None
    booking_datetime_utc: datetime | None
    stops: int | None
    flight_duration_hours: Decimal | None
    provenance: dict[str, Any]
    issues: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, str] = field(default_factory=dict)

    def fingerprint(self) -> str:
        fare = f"{self.observed_fare:.2f}" if self.observed_fare is not None else ""
        observed = (
            self.observation_timestamp_utc.isoformat()
            if self.observation_timestamp_utc is not None
            else ""
        )
        departure = (
            self.departure_datetime_utc.isoformat()
            if self.departure_datetime_utc is not None
            else ""
        )
        parts = [
            self.source_provider,
            self.origin,
            self.destination,
            self.airline,
            self.cabin_class,
            fare,
            self.currency,
            observed,
            departure,
            self.source_reference or "",
        ]
        return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


@dataclass
class MappingReport:
    mapping: dict[str, str | None]
    detected: list[str]
    missing: list[str]
    extra: list[str]
    conversions: list[str]
    warnings: list[str]

    def as_dict(self) -> dict[str, Any]:
        return {
            "mapping": self.mapping,
            "detected": self.detected,
            "missing": self.missing,
            "extra": self.extra,
            "conversions": self.conversions,
            "warnings": self.warnings,
        }


def detect_mapping(headers: list[str], *, extra_columns_allowed: bool = True) -> MappingReport:
    """Match headers to canonical fields using the documented alias table."""
    lookup: dict[str, str] = {}
    for header in headers:
        normalised = normalise_header(header)
        if normalised and normalised not in lookup:
            lookup[normalised] = header

    mapping: dict[str, str | None] = {}
    detected: list[str] = []
    missing: list[str] = []
    conversions: list[str] = []
    used: set[str] = set()

    for canonical, aliases in ALIASES.items():
        column = next((lookup[alias] for alias in aliases if alias in lookup), None)
        mapping[canonical] = column
        if column is None:
            if canonical in REQUIRED_FIELDS:
                missing.append(canonical)
            continue
        detected.append(canonical)
        used.add(column)
        if canonical == "flight_duration_hours" and normalise_header(column) in MINUTES_HEADERS:
            conversions.append("duration_minutes_to_hours")

    extra = [header for header in headers if header not in used]
    warnings: list[str] = []
    if missing:
        warnings.append(
            "Required column(s) not found in the file: " + ", ".join(missing) + "."
        )
    if extra:
        warnings.append(
            f"{len(extra)} column(s) were not mapped and are ignored: " + ", ".join(extra[:8])
        )
    return MappingReport(
        mapping=mapping,
        detected=detected,
        missing=missing,
        extra=extra,
        conversions=conversions,
        warnings=warnings,
    )


def _text(value: str | None) -> str:
    return "" if value is None else str(value).strip()


def _parse_decimal(text: str) -> Decimal | None:
    cleaned = _text(text).translate(_CURRENCY_SYMBOLS)
    if not cleaned or not _NUMBER.match(cleaned):
        return None
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        return None
    if not value.is_finite():
        return None
    return value


def _parse_timestamp(text: str) -> tuple[datetime | None, bool, bool]:
    """Return ``(utc_datetime, assumed_utc, date_only)``."""
    raw = _text(text)
    if not raw:
        return None, False, False
    if _EPOCH_SECONDS.match(raw):
        return datetime.fromtimestamp(int(raw), UTC), False, False
    if _EPOCH_MILLIS.match(raw):
        return datetime.fromtimestamp(int(raw) / 1000, UTC), False, False

    iso = raw.replace("Z", "+00:00").replace("z", "+00:00")
    parsed: datetime | None = None
    try:
        parsed = datetime.fromisoformat(iso)
    except ValueError:
        for fmt in _TIME_FORMATS:
            try:
                parsed = datetime.strptime(raw, fmt)
                break
            except ValueError:
                continue
    if parsed is None:
        return None, False, False

    date_only = parsed.hour == 0 and parsed.minute == 0 and parsed.second == 0 and ":" not in raw
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC), True, date_only
    return parsed.astimezone(UTC), False, date_only


def _parse_stops(text: str) -> int | None:
    raw = _text(text).lower()
    if not raw:
        return None
    if raw in STOP_ALIASES:
        return STOP_ALIASES[raw]
    try:
        value = int(float(raw))
    except ValueError:
        return None
    return value if 0 <= value <= 3 else None


def _match_catalogue(value: str, catalogue: set[str]) -> str | None:
    """Case/separator-insensitive match against the model's own catalogue."""
    if not value:
        return None
    key = re.sub(r"[^a-z0-9]", "", value.lower())
    for entry in catalogue:
        if re.sub(r"[^a-z0-9]", "", entry.lower()) == key:
            return entry
    return None


def normalise_cell_value(field_name: str, value: str, catalogue: dict[str, set[str]]) -> str:
    """Canonical spelling when the catalogue knows the value, otherwise the trimmed input."""
    if field_name in {"origin", "destination"}:
        matched = _match_catalogue(_text(value), catalogue["cities"])
        return matched or _text(value).title()
    if field_name == "airline":
        matched = _match_catalogue(_text(value), catalogue["airlines"])
        return matched or _text(value)
    if field_name == "cabin_class":
        key = _text(value).lower()
        return CABIN_ALIASES.get(key, _text(value))
    if field_name == "currency":
        return _text(value).upper()
    return _text(value)


def _raw_inputs(rows: list[list[str]], headers: list[str], index: int) -> dict[str, str]:
    return {header: rows[index][position] for position, header in enumerate(headers)}


def normalise_row(
    *,
    row_number: int,
    source_row: int,
    raw: dict[str, str],
    mapping: dict[str, str | None],
    conversions: set[str],
    provider: str,
    catalogue: dict[str, set[str]],
    collected_at: datetime,
    provenance_base: dict[str, Any],
) -> Candidate:
    """Convert one raw row into a candidate. Never raises; records what could not be converted."""
    issues: list[dict[str, Any]] = []

    def cell(field_name: str) -> str:
        column = mapping.get(field_name)
        if not column:
            return ""
        return _text(raw.get(column))

    provider_value = cell("source_provider") or provider
    reference = cell("source_reference") or None
    if reference and _CONTROL_CHARS.search(reference):
        issues.append(
            issue(
                "rejected",
                "INVALID_TEXT",
                "source_reference contains control characters.",
                "source_reference",
            )
        )
        reference = None
    if reference and len(reference) > 128:
        issues.append(
            issue(
                "rejected",
                "INVALID_TEXT",
                "source_reference is longer than 128 characters.",
                "source_reference",
            )
        )
        reference = reference[:128]

    origin_raw = cell("origin")
    destination_raw = cell("destination")
    airline_raw = cell("airline")
    cabin_raw = cell("cabin_class")
    currency_raw = cell("currency")

    origin = normalise_cell_value("origin", origin_raw, catalogue) if origin_raw else ""
    destination = (
        normalise_cell_value("destination", destination_raw, catalogue) if destination_raw else ""
    )
    airline = normalise_cell_value("airline", airline_raw, catalogue) if airline_raw else ""
    cabin_class = (
        normalise_cell_value("cabin_class", cabin_raw, catalogue) if cabin_raw else ""
    )
    currency = normalise_cell_value("currency", currency_raw, catalogue) if currency_raw else ""

    fare_text = cell("observed_fare")
    observed_fare = _parse_decimal(fare_text) if fare_text else None
    if fare_text and observed_fare is None:
        issues.append(
            issue(
                "rejected",
                "INVALID_NUMBER",
                f"observed_fare={fare_text!r} is not a number.",
                "observed_fare",
            )
        )

    observed_at, observed_assumed, _ = _parse_timestamp(cell("observation_timestamp_utc"))
    observed_text = cell("observation_timestamp_utc")
    if observed_text and observed_at is None:
        issues.append(
            issue(
                "rejected",
                "INVALID_TIMESTAMP",
                f"observation_timestamp_utc={observed_text!r} is not a valid timestamp.",
                "observation_timestamp_utc",
            )
        )
    if observed_at is not None and observed_assumed:
        issues.append(
            issue(
                "warning",
                "TIMESTAMP_ASSUMED_UTC",
                "observation_timestamp_utc had no timezone offset and was recorded as UTC.",
                "observation_timestamp_utc",
            )
        )

    collection_at, collection_assumed, _ = _parse_timestamp(cell("collection_timestamp_utc"))
    collection_text = cell("collection_timestamp_utc")
    if collection_text and collection_at is None:
        issues.append(
            issue(
                "warning",
                "INVALID_TIMESTAMP",
                "collection_timestamp_utc could not be parsed; the ingestion time was used.",
                "collection_timestamp_utc",
            )
        )
        collection_at = collected_at
    elif collection_at is None:
        collection_at = collected_at
    if collection_text and collection_assumed:
        issues.append(
            issue(
                "warning",
                "TIMESTAMP_ASSUMED_UTC",
                "collection_timestamp_utc had no timezone offset and was recorded as UTC.",
                "collection_timestamp_utc",
            )
        )

    departure_at, departure_assumed, departure_date_only = _parse_timestamp(
        cell("departure_datetime_utc")
    )
    departure_text = cell("departure_datetime_utc")
    if departure_text and departure_at is None:
        issues.append(
            issue(
                "rejected",
                "INVALID_TIMESTAMP",
                f"departure_datetime_utc={departure_text!r} is not a valid timestamp.",
                "departure_datetime_utc",
            )
        )
    if departure_at is not None and departure_assumed:
        issues.append(
            issue(
                "warning",
                "TIMESTAMP_ASSUMED_UTC",
                (
                    "departure_datetime_utc had no timezone and was recorded as UTC"
                    + (" at 00:00 (date only)." if departure_date_only else ".")
                ),
                "departure_datetime_utc",
            )
        )

    booking_at, booking_assumed, _ = _parse_timestamp(cell("booking_datetime_utc"))
    booking_text = cell("booking_datetime_utc")
    if booking_text and booking_at is None:
        issues.append(
            issue(
                "rejected",
                "INVALID_TIMESTAMP",
                f"booking_datetime_utc={booking_text!r} is not a valid timestamp.",
                "booking_datetime_utc",
            )
        )
    if booking_at is not None and booking_assumed:
        issues.append(
            issue(
                "warning",
                "TIMESTAMP_ASSUMED_UTC",
                "booking_datetime_utc had no timezone offset and was recorded as UTC.",
                "booking_datetime_utc",
            )
        )

    stops_text = cell("stops")
    stops = _parse_stops(stops_text) if stops_text else None
    if stops_text and stops is None:
        issues.append(
            issue(
                "warning",
                "INVALID_STOPS",
                f"stops={stops_text!r} is not a recognised stop count and was left empty.",
                "stops",
            )
        )

    duration_text = cell("flight_duration_hours")
    duration: Decimal | None = None
    if duration_text:
        parsed = _parse_decimal(duration_text)
        if parsed is None:
            issues.append(
                issue(
                    "warning",
                    "INVALID_DURATION",
                    f"flight_duration_hours={duration_text!r} is not a number.",
                    "flight_duration_hours",
                )
            )
        else:
            if "duration_minutes_to_hours" in conversions:
                parsed = parsed / Decimal(60)
            duration = parsed.quantize(Decimal("0.01"))

    provenance = {
        **provenance_base,
        "source_row": source_row,
        "column_mapping": {key: value for key, value in mapping.items() if value},
        "conversions": sorted(conversions),
    }

    return Candidate(
        row_number=row_number,
        source_row=source_row,
        source_provider=provider_value,
        source_reference=reference,
        origin=origin,
        destination=destination,
        airline=airline,
        cabin_class=cabin_class,
        observed_fare=observed_fare,
        currency=currency,
        observation_timestamp_utc=observed_at,
        collection_timestamp_utc=collection_at,
        departure_datetime_utc=departure_at,
        booking_datetime_utc=booking_at,
        stops=stops,
        flight_duration_hours=duration,
        provenance=provenance,
        issues=issues,
        raw=raw,
    )


def synthetic_rows(records: list[dict[str, Any]]) -> tuple[list[str], list[list[str]]]:
    """Turn authorized-provider records into the same header/row shape a file has.

    Running an API fetch through the identical normalisation and quality path is what keeps the two
    sources from diverging; no shortcut is taken for provider data.
    """
    headers = [field_name for field_name in CANONICAL_FIELDS]
    rows: list[list[str]] = []
    for record in records:
        row: list[str] = []
        for header in headers:
            value = record.get(header)
            row.append("" if value is None else str(value))
        rows.append(row)
    return headers, rows


def finite(value: float) -> bool:
    return math.isfinite(value)


__all__ = [
    "ALIASES",
    "CANONICAL_FIELDS",
    "REQUIRED_FIELDS",
    "SUPPORTED_CURRENCIES",
    "Candidate",
    "MappingReport",
    "detect_mapping",
    "issue",
    "normalise_cell_value",
    "normalise_row",
    "synthetic_rows",
]
