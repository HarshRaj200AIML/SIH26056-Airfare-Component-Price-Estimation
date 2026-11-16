"""Search spaces and bounded hyperparameter search.

Search runs on a deterministic subsample of the training partition with GroupKFold, so the validation and
test splits stay untouched. The winning configuration is refit on the full training partition by
``src.models.train``.
"""
from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.model_selection import GroupKFold, RandomizedSearchCV

SEARCH_SAMPLE_ROWS = 60_000
N_ITER = 8          # bounded on purpose: 5-minute command budget in this environment
CV_FOLDS = 3

# Per-family compute budget. Exact (non-histogram) boosting and 300-tree forests cost far more per fit,
# so their searches are smaller. The winning configuration is still refit on the FULL training partition.
# This sandbox reports 2 CPU cores. Search budgets are therefore deliberately small: a wide sweep
# would cost tens of minutes per model for marginal gains. Best configs are refit on the FULL
# training partition, and every reported CV MAE carries this budget so it is not over-read.
BUDGET = {
    "gradient_boosting": {"n_iter": 2, "rows": 25_000},
    "random_forest": {"n_iter": 2, "rows": 25_000},
    "extra_trees": {"n_iter": 2, "rows": 25_000},
    "catboost": {"n_iter": 2, "rows": 30_000},
    "xgboost": {"n_iter": 3, "rows": 40_000},
    "lightgbm": {"n_iter": 3, "rows": 40_000},
}


def search_budget(model_name: str) -> dict[str, int]:
    return BUDGET.get(model_name, {"n_iter": N_ITER, "rows": SEARCH_SAMPLE_ROWS})


def search_spaces(seed: int = 42) -> dict[str, dict[str, list[Any]]]:
    """Compact, defensible spaces. Ranges are bounded for 210k rows, not a leaderboard sweep."""
    return {
        "random_forest": {
            "model__n_estimators": [100, 150],
            "model__max_depth": [12, 20],
            "model__min_samples_leaf": [2, 8],
            "model__max_features": [0.4, 0.7],
        },
        "extra_trees": {
            "model__n_estimators": [100, 150],
            "model__max_depth": [12, 20],
            "model__min_samples_leaf": [2, 8],
            "model__max_features": [0.4, 0.7],
        },
        "gradient_boosting": {
            "model__n_estimators": [80, 120],
            "model__max_depth": [3, 4],
            "model__learning_rate": [0.05, 0.1],
            "model__subsample": [0.6, 1.0],
        },
        "xgboost": {
            "model__n_estimators": [300, 600],
            "model__max_depth": [4, 6, 8],
            "model__learning_rate": [0.05, 0.1],
            "model__subsample": [0.7, 0.9],
            "model__colsample_bytree": [0.6, 0.9],
            "model__reg_lambda": [1.0, 5.0],
        },
        "lightgbm": {
            "model__n_estimators": [300, 600],
            "model__num_leaves": [31, 63, 127],
            "model__learning_rate": [0.05, 0.1],
            "model__feature_fraction": [0.6, 0.9],
            "model__bagging_fraction": [0.7, 0.9],
            "model__min_child_samples": [20, 50],
        },
        "catboost": {
            "model__iterations": [400, 800],
            "model__depth": [6, 8],
            "model__learning_rate": [0.05, 0.1],
            "model__l2_leaf_reg": [3, 6],
        },
        "ridge": {"model__alpha": [0.1, 1.0, 10.0, 100.0]},
        "lasso": {"model__alpha": [0.1, 1.0, 10.0, 100.0]},
    }


def make_search(pipeline, model_name: str, groups: np.ndarray, seed: int = 42,
                n_iter: int | None = None):
    """RandomizedSearchCV over GroupKFold, scored by MAE (lower is better)."""
    space = search_spaces(seed).get(model_name)
    if not space:
        return None
    n_iter = n_iter or search_budget(model_name)["n_iter"]
    n_combinations = int(np.prod([len(v) for v in space.values()]))
    return RandomizedSearchCV(
        pipeline,
        param_distributions=space,
        n_iter=min(n_iter, n_combinations),
        cv=list(GroupKFold(n_splits=CV_FOLDS).split(np.zeros(len(groups)), groups=groups)),
        scoring="neg_mean_absolute_error",
        random_state=seed,
        n_jobs=1,
        refit=False,
        verbose=0,
    )
