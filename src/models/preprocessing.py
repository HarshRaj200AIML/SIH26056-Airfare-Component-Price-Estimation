"""Leakage-free preprocessing and pipeline construction.

Everything the model needs lives inside one scikit-learn ``Pipeline``: imputation, scaling and one-hot
encoding are fitted on the training fold only, and the same object is serialised for inference.
"""
from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.models.feature_spec import CATEGORICAL_FEATURES, NUMERIC_FEATURES, TARGET


class LogTargetRegressor(RegressorMixin, BaseEstimator):
    """Wrap an estimator so it trains on log1p(y) and predicts in the original units.

    Inherits from scikit-learn's ``BaseEstimator``/``RegressorMixin`` so that ``get_params``,
    ``set_params``, cloning and ``check_is_fitted`` all behave: without them sklearn 1.9 raises on
    ``Pipeline.predict`` because the last step has no ``__sklearn_tags__``.

    Not used for the primary runs — only for the documented log-target experiment.
    """

    def __init__(self, estimator=None):
        self.estimator = estimator

    def fit(self, X, y, **fit_params):
        self.estimator_ = self.estimator.fit(X, np.log1p(np.asarray(y, dtype=float)), **fit_params)
        return self

    def predict(self, X):
        return np.expm1(self.estimator_.predict(X))


def build_preprocessor(scale_numeric: bool) -> ColumnTransformer:
    """Numerical + categorical preprocessing.

    * ``SimpleImputer`` is retained for robustness (the corpus has no missing cells today, but the
      inference path must not crash on a partially specified request).
    * Categorical imputation uses the most frequent level, and ``handle_unknown="ignore"`` makes unseen
      categories encode as all-zeros instead of raising at prediction time.
    * Scaling is applied **only** for linear models; trees are scale-invariant.
    """
    numeric_steps: list[tuple[str, Any]] = [("impute", SimpleImputer(strategy="median"))]
    if scale_numeric:
        numeric_steps.append(("scale", StandardScaler()))

    numeric = Pipeline(numeric_steps)
    categorical = Pipeline([
        ("impute", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=True, dtype=np.float64)),
    ])
    return ColumnTransformer(
        transformers=[
            ("num", numeric, NUMERIC_FEATURES),
            ("cat", categorical, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
        sparse_threshold=0.3,
        verbose_feature_names_out=True,
    )


def build_pipeline(estimator, scale_numeric: bool = False) -> Pipeline:
    """Full estimator: preprocessing + model, fitted as one object (no leakage across folds)."""
    return Pipeline([("prep", build_preprocessor(scale_numeric)), ("model", estimator)])


def feature_names(pipeline: Pipeline) -> list[str]:
    """Post-transform feature names (numeric names + one-hot names)."""
    prep = pipeline.named_steps["prep"]
    return list(prep.get_feature_names_out())


def X_y(df, features: list[str] | None = None):
    """Slice model inputs and target from a Phase 2 feature frame."""
    cols = features or (NUMERIC_FEATURES + CATEGORICAL_FEATURES)
    return df[cols].copy(), df[TARGET].to_numpy(dtype=float)
