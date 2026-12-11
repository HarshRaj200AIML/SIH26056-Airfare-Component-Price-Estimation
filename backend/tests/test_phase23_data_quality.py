"""Unit tests for the Phase 23 normalisation and quality engine.

These run without a database or an HTTP layer: they pin the rules themselves, including the cases a
file upload cannot easily reach (a 30-row group with one extreme fare).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from backend.app.core.config import Settings
from backend.app.services.ingestion.normalization import (
    SUPPORTED_CURRENCIES,
    Candidate,
    detect_mapping,
    normalise_cell_value,
    normalise_row,
)
from backend.app.services.ingestion.quality import QualityEngine, summarise

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
CATALOGUE = {
    "airlines": {"IndiGo", "Air_India", "Vistara", "SpiceJet"},
    "cities": {"Delhi", "Mumbai", "Bangalore", "Chennai", "Kolkata"},
}
COLLECTED = NOW


def make_candidate(**overrides) -> Candidate:
    values = {
        "row_number": 1,
        "source_row": 2,
        "source_provider": "csv_upload",
        "source_reference": "R-1",
        "origin": "Delhi",
        "destination": "Mumbai",
        "airline": "IndiGo",
        "cabin_class": "Economy",
        "observed_fare": Decimal("4280.00"),
        "currency": "INR",
        "observation_timestamp_utc": NOW - timedelta(days=3),
        "collection_timestamp_utc": NOW,
        "departure_datetime_utc": NOW + timedelta(days=10),
        "booking_datetime_utc": None,
        "stops": 0,
        "flight_duration_hours": Decimal("2.17"),
        "provenance": {},
        "issues": [],
        "raw": {},
    }
    values.update(overrides)
    return Candidate(**values)


def engine(**overrides) -> QualityEngine:
    settings = Settings(**{"persistence_enabled": False, **overrides})
    return QualityEngine(settings, CATALOGUE)


# --------------------------------------------------------------------------- mapping
def test_header_mapping_finds_documented_aliases():
    report = detect_mapping(
        [
            "Provider",
            "From",
            "To",
            "Carrier",
            "Class",
            "Price",
            "Currency",
            "Observed At",
            "Terminal",
        ]
    )
    assert report.mapping["origin"] == "From"
    assert report.mapping["destination"] == "To"
    assert report.mapping["airline"] == "Carrier"
    assert report.mapping["cabin_class"] == "Class"
    assert report.mapping["observed_fare"] == "Price"
    assert report.mapping["observation_timestamp_utc"] == "Observed At"
    assert report.missing == []
    assert report.extra == ["Terminal"]
    assert any("not mapped" in warning and "Terminal" in warning for warning in report.warnings)


def test_missing_required_columns_are_named():
    report = detect_mapping(["origin", "destination"])
    assert "airline" in report.missing
    assert "currency" in report.missing


def test_catalogue_spelling_is_canonicalised():
    assert normalise_cell_value("airline", "air india", CATALOGUE) == "Air_India"
    assert normalise_cell_value("origin", "delhi", CATALOGUE) == "Delhi"
    assert normalise_cell_value("cabin_class", "business", CATALOGUE) == "Business"
    assert normalise_cell_value("currency", "inr", CATALOGUE) == "INR"


def test_unknown_values_are_kept_verbatim_for_the_quality_engine():
    assert normalise_cell_value("airline", "Emirates", CATALOGUE) == "Emirates"


# --------------------------------------------------------------------------- normalisation
def normalise(raw: dict[str, str]) -> Candidate:
    return normalise_row(
        row_number=1,
        source_row=2,
        raw=raw,
        mapping={key: key for key in raw},
        conversions=set(),
        provider="csv_upload",
        catalogue=CATALOGUE,
        collected_at=COLLECTED,
        provenance_base={},
    )


def test_currency_symbols_and_commas_are_parsed():
    candidate = normalise({"observed_fare": "₹4,280.50"})
    assert candidate.observed_fare == Decimal("4280.50")


@pytest.mark.parametrize("value", ["abc", "1,2,3x", "NaN", "inf", ""])
def test_unparseable_fares_become_none(value):
    candidate = normalise({"observed_fare": value})
    assert candidate.observed_fare is None


def test_epoch_and_offset_timestamps_are_normalised_to_utc():
    epoch = normalise({"observation_timestamp_utc": "1790000000"})
    assert epoch.observation_timestamp_utc is not None
    assert epoch.observation_timestamp_utc.tzinfo is not None

    offset = normalise({"observation_timestamp_utc": "2026-11-01T11:30:00+05:30"})
    assert offset.observation_timestamp_utc == datetime(2026, 11, 1, 6, 0, tzinfo=UTC)


def test_departure_and_booking_are_independent_fields():
    candidate = normalise(
        {
            "observation_timestamp_utc": "2026-11-01T06:00:00Z",
            "departure_datetime_utc": "2026-11-20T06:00:00Z",
            "booking_datetime_utc": "2026-11-05T06:00:00Z",
        }
    )
    assert candidate.observation_timestamp_utc == datetime(2026, 11, 1, 6, 0, tzinfo=UTC)
    assert candidate.departure_datetime_utc == datetime(2026, 11, 20, 6, 0, tzinfo=UTC)
    assert candidate.booking_datetime_utc == datetime(2026, 11, 5, 6, 0, tzinfo=UTC)


def test_fingerprint_differs_when_any_fact_differs():
    base = normalise({"observed_fare": "4280", "source_reference": "A"})
    assert base.fingerprint() == normalise(
        {"observed_fare": "4280", "source_reference": "A"}
    ).fingerprint()
    changed_reference = normalise({"observed_fare": "4280", "source_reference": "B"})
    assert base.fingerprint() != changed_reference.fingerprint()
    changed_fare = normalise({"observed_fare": "4281", "source_reference": "A"})
    assert base.fingerprint() != changed_fare.fingerprint()
    assert len(base.fingerprint()) == 64


# --------------------------------------------------------------------------- quality rules
def test_a_complete_row_is_accepted():
    result = engine().assess_batch([make_candidate()], known_fingerprints=set())[0]
    assert result.status == "accepted"
    assert result.issues == []


def test_unknown_airline_is_a_warning_not_a_rejection():
    result = engine().assess_batch(
        [make_candidate(airline="Emirates")], known_fingerprints=set()
    )[0]
    assert result.status == "warning"
    assert {entry["code"] for entry in result.issues} == {"UNSUPPORTED_AIRLINE"}


def test_unknown_city_is_a_warning():
    result = engine().assess_batch(
        [make_candidate(destination="Atlantis")], known_fingerprints=set()
    )[0]
    assert result.status == "warning"
    assert "UNSUPPORTED_ROUTE_VALUES" in {entry["code"] for entry in result.issues}


def test_unsupported_currency_is_rejected():
    assert "XYZ" not in SUPPORTED_CURRENCIES
    result = engine().assess_batch(
        [make_candidate(currency="XYZ")], known_fingerprints=set()
    )[0]
    assert result.status == "rejected"
    assert "INVALID_CURRENCY" in {entry["code"] for entry in result.issues}


def test_invalid_cabin_is_rejected():
    result = engine().assess_batch(
        [make_candidate(cabin_class="First")], known_fingerprints=set()
    )[0]
    assert result.status == "rejected"
    assert "INVALID_CABIN" in {entry["code"] for entry in result.issues}


def test_same_origin_and_destination_is_rejected():
    result = engine().assess_batch(
        [make_candidate(destination="Delhi")], known_fingerprints=set()
    )[0]
    assert "IMPOSSIBLE_ROUTE" in {entry["code"] for entry in result.issues}


def test_duplicate_fingerprint_is_rejected_and_never_inserted_twice():
    candidate = make_candidate()
    results = engine().assess_batch(
        [candidate], known_fingerprints={candidate.fingerprint()}
    )
    assert results[0].status == "duplicate"
    assert "DUPLICATE_OBSERVATION" in {entry["code"] for entry in results[0].issues}


def test_the_second_identical_row_in_one_batch_is_the_duplicate():
    first = make_candidate(row_number=1, source_row=2)
    second = make_candidate(row_number=2, source_row=3)
    results = engine().assess_batch([first, second], known_fingerprints=set())
    assert [result.status for result in results] == ["accepted", "duplicate"]


def test_outlier_is_flagged_but_never_dropped():
    candidates = []
    for index in range(32):
        candidates.append(
            make_candidate(
                row_number=index + 1,
                source_row=index + 2,
                source_reference=f"O-{index}",
                observed_fare=Decimal(4000 + (index % 5) * 20),
            )
        )
    candidates.append(
        make_candidate(
            row_number=33,
            source_row=34,
            source_reference="O-OUTLIER",
            observed_fare=Decimal("90000"),
        )
    )
    results = engine().assess_batch(candidates, known_fingerprints=set())
    outlier = results[-1]
    assert outlier.status == "warning"
    assert any(entry["code"] == "OUTLIER_FARE" for entry in outlier.issues)
    # Everything else is unaffected: an outlier does not poison its neighbours.
    assert all(result.status == "accepted" for result in results[:-1])


def test_a_small_group_is_never_called_an_outlier():
    candidates = [
        make_candidate(row_number=1, source_row=2, source_reference="S-1"),
        make_candidate(
            row_number=2,
            source_row=3,
            source_reference="S-2",
            observed_fare=Decimal("90000"),
        ),
    ]
    results = engine().assess_batch(candidates, known_fingerprints=set())
    # 90,000 is above the ₹300,000 suspicious bound? No: below it, so only the group rule could fire,
    # and with two rows there is no evidence.
    assert all("OUTLIER_FARE" not in {entry["code"] for entry in result.issues} for result in results)


def test_conflicting_provider_reference_is_flagged():
    first = make_candidate(row_number=1, source_row=2, source_reference="SAME", observed_fare=Decimal("4000"))
    second = make_candidate(row_number=2, source_row=3, source_reference="SAME", observed_fare=Decimal("5000"))
    results = engine().assess_batch([first, second], known_fingerprints=set())
    assert all(
        "SUSPICIOUS_PROVIDER_RECORD" in {entry["code"] for entry in result.issues}
        for result in results
    )


def test_impossible_booking_ordering_is_rejected():
    observed = NOW - timedelta(days=3)
    result = engine().assess_batch(
        [
            make_candidate(
                observation_timestamp_utc=observed,
                booking_datetime_utc=observed - timedelta(days=1),
            )
        ],
        known_fingerprints=set(),
    )[0]
    assert result.status == "rejected"
    assert "IMPOSSIBLE_ORDERING" in {entry["code"] for entry in result.issues}


def test_booking_after_departure_is_rejected():
    result = engine().assess_batch(
        [
            make_candidate(
                booking_datetime_utc=NOW + timedelta(days=11),
            )
        ],
        known_fingerprints=set(),
    )[0]
    assert "IMPOSSIBLE_ORDERING" in {entry["code"] for entry in result.issues}


def test_summarise_counts_every_status():
    candidates = [
        make_candidate(row_number=1, source_row=2, source_reference="A"),
        make_candidate(row_number=2, source_row=3, source_reference="A"),
        make_candidate(row_number=3, source_row=4, source_reference="B", currency="QQQ"),
    ]
    results = engine().assess_batch(candidates, known_fingerprints=set())
    summary = summarise(results)
    assert summary["accepted"] == 1
    assert summary["duplicate"] == 1
    assert summary["rejected"] == 1
    assert summary["accepted"] + summary["duplicate"] + summary["rejected"] == 3
