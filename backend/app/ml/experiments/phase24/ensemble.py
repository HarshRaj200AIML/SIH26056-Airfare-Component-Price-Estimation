"""A minimal, picklable weighted ensemble over already-fitted Phase 24 pipelines.

The ensemble has no fitting step: weights are chosen on validation data only (see
``analysis.best_blend_weights``), and the members are full-training-partition models. Keeping the class
small and dependency-free means the persisted artifact can be loaded with joblib exactly like a single
model, while remaining explicitly marked experimental.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np
import pandas as pd


class WeightedEnsemble:
    """Weighted average of member predictions. Members are fitted pipelines."""

    def __init__(self, members: Sequence[dict[str, Any]]):
        if len(members) < 2:
            raise ValueError("an ensemble needs at least two members")
        self.members = [dict(m) for m in members]

    @property
    def weights(self) -> dict[str, float]:
        return {m["experiment_id"]: float(m["weight"]) for m in self.members}

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        preds = [np.asarray(m["pipeline"].predict(X), dtype=float) for m in self.members]
        weights = [float(m["weight"]) for m in self.members]
        total = float(sum(weights))
        if total <= 0:
            raise ValueError("ensemble weights must sum to a positive number")
        return np.average(np.vstack(preds), axis=0, weights=weights)

    def describe(self) -> dict[str, Any]:
        return {
            "kind": "weighted_ensemble",
            "members": [{"experiment_id": m["experiment_id"], "model_label": m.get("model_label"),
                         "weight": float(m["weight"])} for m in self.members],
            "note": "weights chosen on the validation split only; test never used to choose them",
        }
