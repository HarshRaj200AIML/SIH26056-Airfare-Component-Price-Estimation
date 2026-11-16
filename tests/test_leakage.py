"""Split and leakage tests (synthetic fixtures)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.config import load_config
from src.features.build_features import build_feature_dataset
from src.validation import leakage_checks


def _feature_frame(n_groups: int = 40, per_group: int = 5) -> pd.DataFrame:
    rows = []
    rng = np.random.default_rng(7)
    rid = 0
    cities = ["Delhi", "Mumbai", "Bangalore", "Chennai"]
    for g in range(n_groups):
        src, dst = cities[g % 4], cities[(g + 1) % 4]
        for k in range(per_group):
            rows.append({
                "row_id": rid,
                "airline": ["IndiGo", "Vistara", "Air India"][g % 3],
                "flight": f"F{g}",
                "source_city": src,
                "destination_city": dst,
                "class": "Economy" if g % 4 else "Business",
                "departure_time": "Morning",
                "arrival_time": "Afternoon",
                "stops": 0,
                "duration": float(1.5 + (g % 5) * 0.5),
                "days_left": 1 + k * 6,
                "price": float(4000 + g * 50 + rng.integers(0, 400)),
            })
            rid += 1
    return build_feature_dataset(pd.DataFrame(rows))[0]


def test_group_split_is_disjoint_and_complete():
    cfg = load_config()
    feat = _feature_frame()
    res = leakage_checks.make_splits(feat, cfg)
    df = res["df"]
    assert df["split"].notna().all()
    assert set(df["split"]) == {"train", "validation", "test"}
    groups = {s: set(sub["itinerary_group_id"]) for s, sub in df.groupby("split")}
    assert not (groups["train"] & groups["validation"])
    assert not (groups["train"] & groups["test"])
    assert not (groups["validation"] & groups["test"])


def test_group_split_ratios_are_approximately_respected():
    cfg = load_config()
    df = leakage_checks.make_splits(_feature_frame(), cfg)["df"]
    shares = df["split"].value_counts(normalize=True)
    assert 0.6 <= shares["train"] <= 0.8
    assert 0.08 <= shares["validation"] <= 0.22
    assert 0.08 <= shares["test"] <= 0.22


def test_group_split_is_deterministic():
    cfg = load_config()
    a = leakage_checks.make_splits(_feature_frame(), cfg)["df"]
    b = leakage_checks.make_splits(_feature_frame(), cfg)["df"]
    pd.testing.assert_series_equal(a["split"], b["split"])


def test_protocol_declares_chronology_unsupported_without_date():
    cfg = load_config()
    feat = _feature_frame()
    feas = leakage_checks.protocol_feasibility(feat, cfg)
    assert feas["date_column_present"] is False
    assert feas["protocol_supported"] is False
    assert "departure_date" in feas["reason"]


def test_chronological_split_used_when_date_present():
    cfg = load_config()
    cfg["split"]["strategy"] = "auto"
    feat = _feature_frame()
    dates = pd.date_range("2022-02-11", periods=len(feat), freq="h").astype(str)
    feat = feat.assign(departure_date=dates)
    res = leakage_checks.make_splits(feat, cfg)
    assert res["strategy"] == "chronological"
    ordered = res["df"].sort_values("departure_date")["split"].tolist()
    first_test = ordered.index("test")
    assert "train" not in ordered[first_test:]        # no train rows after the test block starts


def test_audit_detects_no_group_overlap_and_passes_critical_checks():
    cfg = load_config()
    df = leakage_checks.make_splits(_feature_frame(), cfg)["df"]
    audit = leakage_checks.audit(df, df)
    assert audit["failed"] == []
    assert "group_disjointness" in audit["passed"]
    assert "target_and_forbidden_features" in audit["passed"]


def test_audit_flags_temporal_check_as_warning():
    cfg = load_config()
    df = leakage_checks.make_splits(_feature_frame(), cfg)["df"]
    audit = leakage_checks.audit(df, df)
    assert "temporal_ordering" in audit["warned"]


def test_audit_raises_on_injected_group_leak():
    cfg = load_config()
    df = leakage_checks.make_splits(_feature_frame(), cfg)["df"]
    leaky = df.copy()
    # move one group into both train and test
    victim = leaky.loc[leaky["split"] == "test", "itinerary_group_id"].iloc[0]
    leaky.loc[leaky["itinerary_group_id"] == victim, "split"] = "test"
    leaky.iloc[0, leaky.columns.get_loc("split")] = "train"
    leaky.iloc[0, leaky.columns.get_loc("itinerary_group_id")] = victim
    with pytest.raises(AssertionError, match="itinerary leakage"):
        leakage_checks.audit(leaky, leaky)
