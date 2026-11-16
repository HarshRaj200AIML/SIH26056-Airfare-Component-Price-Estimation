"""Route features derived purely from the itinerary's own endpoints.

Deliberately excluded here: observation-count / frequency features. They are computable only by
looking across the dataset, so they must be fitted on training folds in Phase 3 and are *not* part
of the exported feature dataset.
"""
from __future__ import annotations

import pandas as pd

METRO_CITIES = {"Delhi", "Mumbai", "Bangalore", "Kolkata", "Hyderabad", "Chennai"}


def build(df: pd.DataFrame) -> pd.DataFrame:
    feats = pd.DataFrame(index=df.index)
    src = df["source_city"].astype(str)
    dst = df["destination_city"].astype(str)

    feats["route"] = src + "-" + dst
    feats["route_id"] = feats["route"]                       # categorical key, encoded in Phase 3
    feats["route_unordered"] = [
        "-".join(sorted([a, b])) for a, b in zip(src, dst)
    ]
    feats["is_metro_pair"] = (src.isin(METRO_CITIES) & dst.isin(METRO_CITIES)).astype("Int64")
    feats["is_same_city"] = (src == dst).astype("Int64")
    return feats
