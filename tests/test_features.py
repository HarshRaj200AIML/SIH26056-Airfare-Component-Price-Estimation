"""Feature-engineering tests (synthetic fixtures, never part of the corpus)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.features import build_features, flight_features, route_features, temporal_features


@pytest.fixture()
def cleaned_frame() -> pd.DataFrame:
    n = 4
    return pd.DataFrame({
        "row_id": np.arange(n),
        "airline": ["IndiGo", "Vistara", "Air India", "SpiceJet"],
        "flight": ["6E-1", "UK-2", "AI-3", "SG-4"],
        "source_city": ["Delhi", "Mumbai", "Delhi", "Chennai"],
        "destination_city": ["Mumbai", "Delhi", "Bangalore", "Kolkata"],
        "class": ["Economy", "Business", "Economy", "Economy"],
        "departure_time": ["Early_Morning", "Night", "Late_Night", "Evening"],
        "arrival_time": ["Morning", "Morning", "Morning", "Night"],
        "stops": [0, 1, 0, 2],
        "duration": [2.0, 3.5, 6.25, 4.0],
        "days_left": [1, 8, 21, 45],
        "price": [5000.0, 40000.0, 9000.0, 7000.0],
    })


def test_duration_minutes(cleaned_frame):
    f = flight_features.build(cleaned_frame)
    assert list(f["duration_minutes"]) == [120, 210, 375, 240]


def test_slot_proxies_and_flags(cleaned_frame):
    f = flight_features.build(cleaned_frame)
    assert f.loc[0, "departure_hour_proxy"] == 4.0
    assert f.loc[2, "is_red_eye"] == 1
    assert f.loc[0, "is_early_departure"] == 1
    assert f["departure_slot_ordinal"].tolist() == [0, 4, 5, 3]


def test_route_features(cleaned_frame):
    f = route_features.build(cleaned_frame)
    assert f.loc[0, "route"] == "Delhi-Mumbai"
    assert f.loc[0, "route_unordered"] == "Delhi-Mumbai"
    assert f.loc[0, "is_metro_pair"] == 1
    assert f["is_same_city"].sum() == 0


def test_booking_window_buckets(cleaned_frame):
    f = build_features.booking_window_features(cleaned_frame["days_left"])
    assert f["booking_window_category"].tolist() == ["0-3", "8-14", "15-30", "31-60"]
    assert f["lead_time_group"].tolist() == ["short", "medium", "medium", "long"]


def test_temporal_features_absent_without_date_column(cleaned_frame):
    feats, status = temporal_features.build(cleaned_frame)
    assert status["available"] is False
    assert feats.empty
    assert "departure_date" in status["columns_absent"]


def test_temporal_features_built_when_date_present(cleaned_frame):
    frame = cleaned_frame.assign(departure_date=["2022-03-01", "2022-03-05", "2022-03-06", "2022-03-31"])
    feats, status = temporal_features.build(frame)
    assert status["available"] is True
    assert feats.loc[0, "departure_month"] == 3
    assert feats.shape[1] >= 10


def test_itinerary_group_is_window_independent(cleaned_frame):
    frame = pd.concat([cleaned_frame, cleaned_frame.assign(row_id=99, days_left=30)],
                      ignore_index=True)
    g = build_features.itinerary_group_id(frame)
    assert g.iloc[0] == g.iloc[len(cleaned_frame)]


def test_no_target_leakage_in_feature_dataset(cleaned_frame):
    feat, status = build_features.build_feature_dataset(cleaned_frame)
    assert build_features.TARGET_COLUMN not in status["feature_allowlist"]
    assert status["forbidden_columns_present_as_features"] == []
    build_features.assert_no_target_leakage(feat)


def test_assert_no_target_leakage_rejects_price():
    with pytest.raises(AssertionError):
        build_features.assert_no_target_leakage(pd.DataFrame(), build_features.FORBIDDEN_FEATURES)
