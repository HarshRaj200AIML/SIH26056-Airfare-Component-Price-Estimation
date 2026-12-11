"""Model families, availability detection and the bounded candidate grids.

Optional families (XGBoost, LightGBM, CatBoost) are *detected*, never installed. When a family is
absent it is reported as NOT AVAILABLE with the exact import error, and the experiment list simply
does not contain it — no placeholder metrics are produced.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from sklearn.ensemble import (
    ExtraTreesRegressor,
    GradientBoostingRegressor,
    HistGradientBoostingRegressor,
    RandomForestRegressor,
)

from .config import MAX_CANDIDATES_PER_FAMILY, SEED, TREE_JOBS

# ------------------------------------------------------------------ availability


def _probe(module: str, attr: str) -> tuple[bool, str]:
    try:
        mod = __import__(module, fromlist=[attr])
        return True, str(getattr(mod, "__version__", "unknown"))
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


OPTIONAL = {
    "xgboost": _probe("xgboost", "XGBRegressor"),
    "lightgbm": _probe("lightgbm", "LGBMRegressor"),
    "catboost": _probe("catboost", "CatBoostRegressor"),
    "optuna": _probe("optuna", "create_study"),
}


def optional_availability() -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for name, (available, detail) in OPTIONAL.items():
        out[name] = {
            "available": available,
            "version": detail if available else None,
            "reason": None if available else f"not installed in this environment ({detail})",
            "status": "AVAILABLE" if available else "NOT AVAILABLE",
        }
    return out


# ------------------------------------------------------------------ factories

BASE_RF = {"n_estimators": 100, "max_depth": 12, "max_features": 0.4, "min_samples_leaf": 2,
           "random_state": SEED, "n_jobs": TREE_JOBS}


def _rf(**overrides: Any) -> Callable[[], Any]:
    params = {**BASE_RF, **overrides}
    return lambda: RandomForestRegressor(**params)


def _et(**overrides: Any) -> Callable[[], Any]:
    params = {"n_estimators": 100, "max_depth": 12, "max_features": 0.4, "min_samples_leaf": 2,
              "random_state": SEED, "n_jobs": TREE_JOBS, **overrides}
    return lambda: ExtraTreesRegressor(**params)


def _hgb(**overrides: Any) -> Callable[[], Any]:
    params = {"learning_rate": 0.1, "max_iter": 300, "max_leaf_nodes": 31, "max_depth": None,
              "min_samples_leaf": 20, "l2_regularization": 0.0, "early_stopping": False,
              "random_state": SEED, **overrides}
    return lambda: HistGradientBoostingRegressor(**params)


def _gb(**overrides: Any) -> Callable[[], Any]:
    params = {"n_estimators": 120, "max_depth": 3, "learning_rate": 0.1, "subsample": 0.8,
              "random_state": SEED, **overrides}
    return lambda: GradientBoostingRegressor(**params)


FAMILIES: dict[str, dict[str, Any]] = {
    "random_forest": {"label": "Random Forest", "kind": "bagging", "factory": _rf},
    "extra_trees": {"label": "Extra Trees", "kind": "bagging", "factory": _et},
    "hist_gradient_boosting": {"label": "HistGradientBoosting", "kind": "boosting_hist",
                               "factory": _hgb},
    "gradient_boosting": {"label": "Gradient Boosting", "kind": "boosting_exact", "factory": _gb},
}

BASELINE_ID = "baseline_rf_phase3"


def baseline_candidate() -> dict[str, Any]:
    """The immutable Phase 3 configuration, re-fit here purely as a comparison baseline."""
    params = {"n_estimators": 100, "max_depth": 12, "max_features": 0.4, "min_samples_leaf": 2,
              "min_samples_split": 2, "random_state": SEED}
    return {
        "candidate_id": BASELINE_ID,
        "family": "random_forest",
        "label": "Random Forest (Phase 3 baseline)",
        "hyperparameters": params,
        "factory": _rf(n_estimators=100, max_depth=12, max_features=0.4, min_samples_leaf=2),
        "notes": "Phase 3 configuration re-fit under the Phase 24 harness; reference, never a candidate "
                 "for promotion.",
        "scale_numeric": False,
    }


def candidate_grid() -> list[dict[str, Any]]:
    """The bounded, explicit candidate set. At most MAX_CANDIDATES_PER_FAMILY per family."""
    out: list[dict[str, Any]] = []

    def add(family: str, tag: str, params: dict[str, Any], factory: Callable[[], Any],
            notes: str = "") -> None:
        out.append({"candidate_id": f"{family}_{tag}", "family": family,
                    "label": f"{FAMILIES[family]['label']} ({tag})",
                    "hyperparameters": params, "factory": factory, "notes": notes,
                    "scale_numeric": False})

    # --- Random Forest: controlled one-factor variations around the Phase 3 configuration -------
    add("random_forest", "baseline", {"n_estimators": 100, "max_depth": 12, "max_features": 0.4,
                                      "min_samples_leaf": 2},
        _rf(), "Phase 3 configuration")
    add("random_forest", "trees_200", {"n_estimators": 200, "max_depth": 12, "max_features": 0.4,
                                       "min_samples_leaf": 2}, _rf(n_estimators=200),
        "more trees, same capacity")
    add("random_forest", "depth_20", {"n_estimators": 100, "max_depth": 20, "max_features": 0.4,
                                      "min_samples_leaf": 2}, _rf(max_depth=20),
        "deeper trees")
    add("random_forest", "depth_none", {"n_estimators": 100, "max_depth": None, "max_features": 0.4,
                                        "min_samples_leaf": 4}, _rf(max_depth=None, min_samples_leaf=4),
        "unbounded depth with larger leaves")
    add("random_forest", "mf_0.7", {"n_estimators": 100, "max_depth": 12, "max_features": 0.7,
                                    "min_samples_leaf": 2}, _rf(max_features=0.7),
        "wider feature sampling")
    add("random_forest", "mf_0.2", {"n_estimators": 100, "max_depth": 12, "max_features": 0.2,
                                    "min_samples_leaf": 2}, _rf(max_features=0.2),
        "narrow feature sampling")
    add("random_forest", "leaf_8", {"n_estimators": 100, "max_depth": 12, "max_features": 0.4,
                                    "min_samples_leaf": 8}, _rf(min_samples_leaf=8),
        "larger leaves")
    add("random_forest", "max_samples_0.7", {"n_estimators": 100, "max_depth": 12,
                                             "max_features": 0.4, "min_samples_leaf": 2,
                                             "max_samples": 0.7},
        _rf(max_samples=0.7), "subsampled bootstrap")

    # --- Extra Trees --------------------------------------------------------------------------
    add("extra_trees", "baseline", {"n_estimators": 100, "max_depth": 12, "max_features": 0.4,
                                    "min_samples_leaf": 2}, _et(), "Phase 3 Extra Trees capacity")
    add("extra_trees", "depth_none", {"n_estimators": 100, "max_depth": None, "max_features": 0.4,
                                      "min_samples_leaf": 4}, _et(max_depth=None, min_samples_leaf=4),
        "unbounded depth")
    add("extra_trees", "mf_0.7", {"n_estimators": 100, "max_depth": 12, "max_features": 0.7,
                                  "min_samples_leaf": 2}, _et(max_features=0.7), "wider features")
    add("extra_trees", "trees_200", {"n_estimators": 200, "max_depth": 12, "max_features": 0.4,
                                     "min_samples_leaf": 2}, _et(n_estimators=200), "more trees")
    add("extra_trees", "split_8", {"n_estimators": 100, "max_depth": 16, "max_features": 0.5,
                                   "min_samples_split": 8, "min_samples_leaf": 2},
        _et(max_depth=16, max_features=0.5, min_samples_split=8), "controlled split cost")

    # --- HistGradientBoosting ------------------------------------------------------------------
    add("hist_gradient_boosting", "base", {"learning_rate": 0.1, "max_iter": 300,
                                           "max_leaf_nodes": 31, "min_samples_leaf": 20,
                                           "l2_regularization": 0.0}, _hgb(), "reference")
    add("hist_gradient_boosting", "lr_0.05_iter_600", {"learning_rate": 0.05, "max_iter": 600,
                                                       "max_leaf_nodes": 31, "min_samples_leaf": 20,
                                                       "l2_regularization": 0.0},
        _hgb(learning_rate=0.05, max_iter=600), "slower learning, more rounds")
    add("hist_gradient_boosting", "leaves_63", {"learning_rate": 0.1, "max_iter": 300,
                                                "max_leaf_nodes": 63, "min_samples_leaf": 20,
                                                "l2_regularization": 0.0},
        _hgb(max_leaf_nodes=63), "more leaves")
    add("hist_gradient_boosting", "leaves_15_l2", {"learning_rate": 0.1, "max_iter": 300,
                                                   "max_leaf_nodes": 15, "min_samples_leaf": 20,
                                                   "l2_regularization": 1.0},
        _hgb(max_leaf_nodes=15, l2_regularization=1.0), "smaller trees, stronger regularisation")
    add("hist_gradient_boosting", "leaf_40", {"learning_rate": 0.1, "max_iter": 300,
                                              "max_leaf_nodes": 31, "min_samples_leaf": 40,
                                              "l2_regularization": 0.0},
        _hgb(min_samples_leaf=40), "larger leaves")
    add("hist_gradient_boosting", "depth_6", {"learning_rate": 0.1, "max_iter": 300,
                                              "max_leaf_nodes": 31, "max_depth": 6,
                                              "min_samples_leaf": 20, "l2_regularization": 0.0},
        _hgb(max_depth=6), "depth capped")

    # --- Gradient Boosting (exact) -------------------------------------------------------------
    add("gradient_boosting", "base", {"n_estimators": 120, "max_depth": 3, "learning_rate": 0.1,
                                      "subsample": 0.8}, _gb(), "reference")
    add("gradient_boosting", "depth_4", {"n_estimators": 120, "max_depth": 4, "learning_rate": 0.1,
                                         "subsample": 0.8}, _gb(max_depth=4), "deeper stumps")
    add("gradient_boosting", "lr_0.05_iter_300", {"n_estimators": 300, "max_depth": 3,
                                                  "learning_rate": 0.05, "subsample": 0.8},
        _gb(n_estimators=300, learning_rate=0.05), "slower learning, more rounds")
    add("gradient_boosting", "subsample_1", {"n_estimators": 120, "max_depth": 3,
                                             "learning_rate": 0.1, "subsample": 1.0},
        _gb(subsample=1.0), "no stochastic subsampling")
    add("gradient_boosting", "leaf_20", {"n_estimators": 150, "max_depth": 3, "learning_rate": 0.1,
                                         "subsample": 0.8, "min_samples_leaf": 20},
        _gb(n_estimators=150, min_samples_leaf=20), "larger leaves")

    # enforce the per-family bound
    bounded: list[dict[str, Any]] = []
    counts: dict[str, int] = {}
    for cand in out:
        family = cand["family"]
        if counts.get(family, 0) >= MAX_CANDIDATES_PER_FAMILY:
            continue
        counts[family] = counts.get(family, 0) + 1
        bounded.append(cand)
    return bounded


def grid_size() -> dict[str, int]:
    counts: dict[str, int] = {}
    for cand in candidate_grid():
        counts[cand["family"]] = counts.get(cand["family"], 0) + 1
    return counts
