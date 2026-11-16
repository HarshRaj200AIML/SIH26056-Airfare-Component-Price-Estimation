"""Declarative validation schemas (pandera) plus column contracts.

Pandera checks are structural; cross-field and domain rules live in ``validate_dataset`` so that
each failure can carry a message a human can act on.
"""
from __future__ import annotations

import pandera.pandas as pa
from pandera.pandas import Check, Column, DataFrameSchema

TIME_SLOTS = ["Early_Morning", "Morning", "Afternoon", "Evening", "Night", "Late_Night"]

REQUIRED_SOURCE_COLUMNS = [
    "airline", "flight", "source_city", "departure_time", "stops",
    "arrival_time", "destination_city", "class", "duration", "days_left", "price",
]

cleaned_schema = DataFrameSchema(
    columns={
        "airline": Column(str, nullable=False, checks=Check.str_length(min_value=2, max_value=40)),
        "flight": Column(str, nullable=False),
        "source_city": Column(str, nullable=False),
        "destination_city": Column(str, nullable=False),
        "class": Column(str, Check.isin(["Economy", "Business"])),
        "departure_time": Column(str, Check.isin(TIME_SLOTS)),
        "arrival_time": Column(str, Check.isin(TIME_SLOTS)),
        "stops": Column("Int64", Check.in_range(0, 3), nullable=True),
        "duration": Column(float, Check.in_range(0.1, 100.0), nullable=True),
        "days_left": Column("Int64", Check.greater_than_or_equal_to(0), nullable=True),
        "price": Column(float, Check.greater_than(0)),
        "row_id": Column("int64", Check.greater_than_or_equal_to(0), unique=True),
    },
    strict=False,
    coerce=False,
)

feature_schema = DataFrameSchema(
    columns={
        "row_id": Column("int64", unique=True),
        "itinerary_group_id": Column(str, nullable=False),
        "route_id": Column(str, nullable=False),
        "duration_minutes": Column("Int64", Check.greater_than(0), nullable=True),
        "total_stops": Column("Int64", Check.in_range(0, 3), nullable=True),
        "days_left": Column("Int64", Check.greater_than_or_equal_to(0), nullable=True),
        "price": Column(float, Check.greater_than(0)),
    },
    strict=False,
    coerce=False,
)


def validate_with_schema(df, schema) -> tuple[bool, list[str]]:
    """Return (ok, messages). Uses pandera's lazy validation to collect all failures."""
    try:
        schema.validate(df, lazy=True)
        return True, []
    except pa.errors.SchemaErrors as exc:
        return False, [str(exc.failure_cases.head(50))]
    except pa.errors.SchemaError as exc:
        return False, [str(exc)]
