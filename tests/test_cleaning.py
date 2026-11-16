"""Cleaning-layer tests.

Fixtures here are tiny hand-written frames (12 rows) used only to exercise code paths. They are
synthetic test data and are never written to the training corpus.
"""
from __future__ import annotations

import pandas as pd
import pytest

from src.config import load_config
from src.data_processing import cleaning


@pytest.fixture()
def raw_frame() -> pd.DataFrame:
    return pd.DataFrame({
        "Unnamed: 0": [0, 1, 2, 3],
        "airline": ["Air_India", "GO_FIRST", "Indigo", "Air_India"],
        "flight": ["AI-887", "G8-334", "6E-5001", "AI-887"],
        "source_city": ["Delhi", "Delhi", "Mumbai", "Delhi"],
        "departure_time": ["Early_Morning", "Afternoon", "Morning", "Early_Morning"],
        "stops": ["zero", "one", "zero", "zero"],
        "arrival_time": ["Morning", "Evening", "Afternoon", "Morning"],
        "destination_city": ["Mumbai", "Mumbai", "Delhi", "Mumbai"],
        "class": ["Economy", "economy", "Business", "Economy"],
        "duration": [2.17, 5.0, 1.9, 2.17],
        "days_left": [1, 12, 30, 15],
        "price": [5953, 8000, 45000, 5953],
    })


def test_standardize_columns_drops_index_artefact(raw_frame):
    out, log = cleaning.standardize_columns(raw_frame)
    assert "Unnamed: 0" not in out.columns
    assert {"airline", "price"} <= set(out.columns)
    assert any(item["action"] == "dropped" for item in log)


def test_airline_and_class_canonicalisation(raw_frame):
    out, _ = cleaning.canonicalize_categories(raw_frame)
    assert set(out["airline"]) == {"Air India", "Go First", "IndiGo"}
    assert set(out["class"]) == {"Economy", "Business"}


def test_stops_mapping_is_ordinal(raw_frame):
    out, _ = cleaning.canonicalize_categories(raw_frame)
    assert set(out["stops"]) == {0, 1}
    assert out["stops"].dtype.kind in "iu"


def test_clean_dataset_preserves_rows_and_assigns_ids(raw_frame):
    cfg = load_config()
    cleaned, log = cleaning.clean_dataset(raw_frame, cfg)
    assert len(cleaned) == 4                      # no exact duplicates in this fixture
    assert cleaned["row_id"].is_unique
    assert cleaned["currency"].eq("INR").all()
    assert "flag_fare_nonpositive" in cleaned.columns


def test_exact_duplicates_dropped_and_logged(raw_frame):
    cfg = load_config()
    duplicated = pd.concat([raw_frame, raw_frame.iloc[[0]]], ignore_index=True)
    cleaned, log = cleaning.clean_dataset(duplicated, cfg)
    assert len(cleaned) == 4
    dedup = log[log["action"] == "drop_exact_duplicates"]
    assert int(dedup["rows_affected"].iloc[0]) == 1


def test_flags_do_not_modify_values(raw_frame):
    cfg = load_config()
    cleaned, _ = cleaning.clean_dataset(raw_frame, cfg)
    assert cleaned.loc[cleaned["row_id"] == 0, "price"].iloc[0] == 5953
    assert cleaned["flag_fare_nonpositive"].sum() == 0


def test_implausible_fare_is_flagged_not_dropped(raw_frame):
    cfg = load_config()
    frame = raw_frame.copy()
    frame.loc[1, "price"] = 10_000_000
    cleaned, _ = cleaning.clean_dataset(frame, cfg)
    assert len(cleaned) == 4
    assert bool(cleaned.loc[1, "flag_fare_out_of_policy"])


def test_missing_required_column_raises(raw_frame):
    cfg = load_config()
    with pytest.raises(ValueError, match="missing required columns"):
        cleaning.clean_dataset(raw_frame.drop(columns=["price"]), cfg)
