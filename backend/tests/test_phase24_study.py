"""Phase 24 protocol guards and analysis helpers.

These are the properties that must hold regardless of which model wins: isolated writes, bounded
search, Phase 3 definitions preserved, MAPE policy, validation-only weighting, and honest handling of
optional libraries that are not installed.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from backend.app.ml.experiments.phase24 import analysis, registry
from backend.app.ml.experiments.phase24.config import (
    EXPERIMENTS_DIR,
    MAX_CANDIDATES_PER_FAMILY,
    PHASE3_MODEL_PATH,
    Phase24Error,
    REPO_ROOT,
    assert_isolated_path,
    make_experiment_id,
)
from backend.app.ml.experiments.phase24.ensemble import WeightedEnsemble
from backend.app.ml.experiments.phase24.metrics import extended_metrics, segment_metrics
from src.evaluation.metrics import regression_metrics


# ------------------------------------------------------------------ isolation guards

def test_isolated_path_accepts_only_phase24_artifacts():
    assert assert_isolated_path(EXPERIMENTS_DIR / "x" / "model.joblib")
    with pytest.raises(Phase24Error):
        assert_isolated_path(REPO_ROOT / "models" / "phase3" / "best_model.joblib")
    with pytest.raises(Phase24Error):
        assert_isolated_path(Path(REPO_ROOT) / "backend" / "app" / "main.py")


def test_active_model_path_is_never_a_write_target():
    with pytest.raises(Phase24Error):
        assert_isolated_path(PHASE3_MODEL_PATH)


# ------------------------------------------------------------------ bounded search

def test_candidate_grid_is_bounded_per_family_and_unique():
    candidates = registry.candidate_grid()
    counts: dict[str, int] = {}
    for candidate in candidates:
        counts[candidate["family"]] = counts.get(candidate["family"], 0) + 1
    assert all(count <= MAX_CANDIDATES_PER_FAMILY for count in counts.values())
    assert len({c["candidate_id"] for c in candidates}) == len(candidates)


def test_candidate_grid_contains_only_available_families():
    available = {name for name, status in registry.optional_availability().items()
                 if status["available"]}
    present = {candidate["family"] for candidate in registry.candidate_grid()}
    for optional in ("xgboost", "lightgbm", "catboost"):
        if optional not in available:
            assert optional not in present


def test_optional_library_status_is_explicit():
    for name, status in registry.optional_availability().items():
        assert status["status"] in {"AVAILABLE", "NOT AVAILABLE"}
        if not status["available"]:
            assert status["version"] is None
            assert "not installed" in status["reason"]


def test_experiment_id_is_deterministic_and_config_sensitive():
    params = {"n_estimators": 100, "max_depth": 12}
    first = make_experiment_id("random_forest", "screen", params, "random_forest_baseline")
    second = make_experiment_id("random_forest", "screen", dict(reversed(list(params.items()))),
                                "random_forest_baseline")
    different = make_experiment_id("random_forest", "screen", {"n_estimators": 200}, "x")
    assert first == second
    assert first != different
    assert first.startswith("p24_screen_random_forest")


# ------------------------------------------------------------------ metric definitions

def test_extended_metrics_keep_phase3_definitions():
    y = np.array([1000.0, 2500.0, 4000.0, 9999.0])
    pred = np.array([1100.0, 2400.0, 4300.0, 9500.0])

    base = regression_metrics(y, pred)
    extended = extended_metrics(y, pred)
    for key in ("mae", "rmse", "r2", "mape_pct", "mdape_pct", "p90_abs_error", "bias_mean_error"):
        assert extended[key] == base[key]

    assert extended["underprediction_rate"] + extended["overprediction_rate"] == pytest.approx(1.0)
    assert extended["max_abs_error"] >= extended["p99_abs_error"] >= extended["median_abs_error"]


def test_mape_excludes_zero_actuals_and_counts_them():
    y = np.array([0.0, 100.0, 200.0])
    pred = np.array([10.0, 110.0, 180.0])

    metrics = extended_metrics(y, pred)

    assert metrics["mape_excluded_rows"] == 1
    # |110-100|/100 = 10% and |180-200|/200 = 10%; the zero actual is excluded, not counted as an error.
    assert metrics["mape_pct"] == pytest.approx(10.0)


def test_segment_metrics_flag_small_groups_instead_of_hiding_them():
    frame = segment_metrics(
        np.array([1000.0, 1100.0, 5000.0]),
        np.array([1050.0, 1000.0, 4000.0]),
        pd.Series(["big", "big", "tiny"]),
        min_rows=2,
    )

    tiny = frame[frame["group"] == "tiny"].iloc[0]
    assert tiny["n"] == 1
    assert bool(tiny["sufficient_sample"]) is False
    assert set(frame.columns) >= {"mae", "rmse", "bias", "n", "sufficient_sample"}


# ------------------------------------------------------------------ ensembles

class _Stub:
    def __init__(self, value: float):
        self.value = value

    def predict(self, X):  # noqa: ARG002 - stub
        return np.full(len(X), self.value)


def test_ensemble_requires_two_members():
    with pytest.raises(ValueError):
        WeightedEnsemble([{"experiment_id": "a", "weight": 1.0, "pipeline": _Stub(1.0)}])


def test_ensemble_predicts_a_weighted_average():
    ensemble = WeightedEnsemble([
        {"experiment_id": "a", "weight": 0.75, "pipeline": _Stub(100.0)},
        {"experiment_id": "b", "weight": 0.25, "pipeline": _Stub(200.0)},
    ])

    assert ensemble.predict(pd.DataFrame({"x": [1, 2]})).tolist() == [125.0, 125.0]
    assert ensemble.weights == {"a": 0.75, "b": 0.25}


def test_blend_weights_are_chosen_on_validation_predictions_only():
    y_val = np.array([100.0, 200.0, 300.0])
    preds = {"good": y_val + 1.0, "bad": y_val + 100.0}

    best = analysis.best_blend_weights(preds, y_val, step=0.1)

    assert best["weights"]["good"] == pytest.approx(1.0)
    assert best["weights"]["bad"] == pytest.approx(0.0)
    assert best["mae"] == pytest.approx(1.0)


def test_blend_rejects_zero_total_weight():
    with pytest.raises(ValueError):
        analysis.blend([np.array([1.0]), np.array([2.0])], [0.0, 0.0])


def test_ranking_uses_validation_mae_and_ignores_test():
    better_test_but_worse_validation = {
        "status": "completed", "metrics_validation": {"mae": 200.0, "rmse": 300.0},
        "metrics_test": {"mae": 10.0}, "experiment_id": "a", "stage": "final",
        "model_family": "random_forest", "model_label": "a",
    }
    better_validation = {
        "status": "completed", "metrics_validation": {"mae": 100.0, "rmse": 400.0},
        "metrics_test": {"mae": 999.0}, "experiment_id": "b", "stage": "final",
        "model_family": "random_forest", "model_label": "b",
    }

    ranked = analysis.rank_candidates([better_test_but_worse_validation, better_validation])

    assert [record["experiment_id"] for record in ranked] == ["b", "a"]


def test_failed_experiments_are_excluded_from_ranking():
    failed = {"status": "failed", "metrics_validation": {"mae": 1.0}, "experiment_id": "x",
              "stage": "screen", "model_family": "extra_trees", "model_label": "x"}
    assert analysis.rank_candidates([failed]) == []
