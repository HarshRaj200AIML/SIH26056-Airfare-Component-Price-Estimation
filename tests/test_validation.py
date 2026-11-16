"""Validation-rule tests (synthetic fixtures)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.config import load_config
from src.validation import schema, validate_dataset


def _frame(**overrides) -> pd.DataFrame:
    base = pd.DataFrame({
        "row_id": [0, 1, 2],
        "airline": ["IndiGo", "Vistara", "Air India"],
        "flight": ["6E-1", "UK-2", "AI-3"],
        "source_city": ["Delhi", "Mumbai", "Delhi"],
        "destination_city": ["Mumbai", "Delhi", "Bangalore"],
        "class": ["Economy", "Business", "Economy"],
        "departure_time": ["Morning", "Night", "Evening"],
        "arrival_time": ["Afternoon", "Morning", "Night"],
        "stops": pd.array([0, 1, 2], dtype="Int64"),
        "duration": [2.0, 3.5, 6.25],
        "days_left": pd.array([1, 8, 21], dtype="Int64"),
        "price": [5000.0, 40000.0, 9000.0],
    })
    for col, value in overrides.items():
        base[col] = value
    return base


def test_clean_frame_passes_all_rules():
    cfg = load_config()
    cfg["_known_airlines"] = ["IndiGo", "Vistara", "Air India"]
    res = validate_dataset.run_validation(_frame(), cfg)
    assert res["rules_error"] == 0
    assert res["schema_ok"] is True


def test_non_positive_fare_is_an_error():
    cfg = load_config()
    cfg["_known_airlines"] = ["IndiGo", "Vistara", "Air India"]
    res = validate_dataset.run_validation(_frame(price=[0.0, 40000.0, 9000.0]), cfg)
    assert res["rules_error"] >= 1
    assert "VR-002" in set(res["errors"]["rule_id"])


def test_negative_days_left_is_an_error():
    cfg = load_config()
    cfg["_known_airlines"] = ["IndiGo", "Vistara", "Air India"]
    res = validate_dataset.run_validation(
        _frame(days_left=pd.array([-3, 8, 21], dtype="Int64")), cfg)
    assert "VR-004" in set(res["errors"]["rule_id"])


def test_same_city_is_a_warning():
    cfg = load_config()
    cfg["_known_airlines"] = ["IndiGo", "Vistara", "Air India"]
    res = validate_dataset.run_validation(_frame(destination_city=["Delhi", "Delhi", "Delhi"]), cfg)
    assert "VR-003" in set(res["warnings"]["rule_id"])


def test_unknown_time_slot_is_a_warning():
    cfg = load_config()
    cfg["_known_airlines"] = ["IndiGo", "Vistara", "Air India"]
    res = validate_dataset.run_validation(_frame(departure_time=["Dawn", "Night", "Evening"]), cfg)
    assert "VR-006" in set(res["warnings"]["rule_id"])


def test_missing_required_column_is_an_error():
    cfg = load_config()
    cfg["_known_airlines"] = ["IndiGo"]
    res = validate_dataset.run_validation(_frame().drop(columns=["flight"]), cfg)
    assert "VR-001" in set(res["errors"]["rule_id"])


def test_duplicate_row_id_is_an_error():
    cfg = load_config()
    cfg["_known_airlines"] = ["IndiGo", "Vistara", "Air India"]
    res = validate_dataset.run_validation(_frame(row_id=[0, 0, 2]), cfg)
    assert "VR-010" in set(res["errors"]["rule_id"])


def test_fare_out_of_policy_is_a_warning_not_an_error():
    cfg = load_config()
    cfg["_known_airlines"] = ["IndiGo", "Vistara", "Air India"]
    res = validate_dataset.run_validation(_frame(price=[5000.0, 1e7, 9000.0]), cfg)
    assert res["rules_error"] == 0
    assert "VR-009" in set(res["warnings"]["rule_id"])


def test_required_source_columns_contract():
    assert "price" in schema.REQUIRED_SOURCE_COLUMNS
    assert "days_left" in schema.REQUIRED_SOURCE_COLUMNS
    assert len(schema.TIME_SLOTS) == 6
