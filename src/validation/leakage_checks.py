"""Split construction and leakage audit.

The Phase 1 protocol is 70/15/15 **chronological on departure_date** with group-disjoint itineraries.
This module first checks whether the corpus can support that, states the answer, and only then falls
back to a documented alternative — it never silently changes the protocol.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from src.features.build_features import FEATURE_ALLOWLIST, FORBIDDEN_FEATURES, TARGET_COLUMN
from src.features.temporal_features import parse_dates


# ---------------------------------------------------------------------------
# split construction
# ---------------------------------------------------------------------------
def protocol_feasibility(df: pd.DataFrame, cfg: dict) -> dict[str, Any]:
    date_col = cfg["split"]["date_column"]
    present = date_col in df.columns
    parsed_pct = 0.0
    if present:
        parsed = parse_dates(df[date_col])
        parsed_pct = float(parsed.notna().mean() * 100)
    return {
        "requested_strategy": "chronological on " + date_col,
        "date_column_present": bool(present),
        "date_parse_ok_pct": round(parsed_pct, 4),
        "protocol_supported": bool(present and parsed_pct > 95),
        "reason": (
            f"'{date_col}' is present and parseable for {parsed_pct:.2f}% of rows"
            if present else
            f"the corpus has no '{date_col}' column; a chronological split cannot be built from it"
        ),
        "consequence": None if present else
        "chronological evaluation is deferred to Phase 3 with a dated corpus; the booking-window "
        "model is evaluated with a group-disjoint deterministic split and its temporal claim is withheld",
    }


def _greedy_group_split(groups: np.ndarray, sizes: np.ndarray, ratios: list[float],
                        seed: int) -> dict[str, np.ndarray]:
    """Assign whole groups to splits, greedily matching target row counts. Deterministic."""
    rng = np.random.default_rng(seed)
    order = rng.permutation(len(groups))
    total = sizes.sum()
    targets = [r * total for r in ratios]
    assigned = {"train": [], "validation": [], "test": []}
    filled = {"train": 0.0, "validation": 0.0, "test": 0.0}
    names = ["train", "validation", "test"]
    for idx in order:
        deficits = [targets[i] - filled[names[i]] for i in range(3)]
        choice = names[int(np.argmax(deficits))]
        assigned[choice].append(groups[idx])
        filled[choice] += sizes[idx]
    return {k: np.array(v, dtype=object) for k, v in assigned.items()}


def make_splits(df: pd.DataFrame, cfg: dict) -> dict[str, Any]:
    strategy = cfg["split"]["strategy"]
    feas = protocol_feasibility(df, cfg)
    if strategy == "auto":
        strategy = "chronological" if feas["protocol_supported"] else "group_random"
    if strategy == "chronological" and not feas["protocol_supported"]:
        raise ValueError("chronological strategy requested but the corpus has no usable date column")

    ratios = cfg["split"]["ratios"]
    seed = cfg["project"]["random_seed"]
    out = df.copy()

    if strategy == "chronological":
        col = cfg["split"]["date_column"]
        dates = parse_dates(out[col])
        out = out.assign(_d=dates).sort_values(["_d", "row_id"]).reset_index(drop=True)
        n = len(out)
        n_train, n_val = int(round(ratios[0] * n)), int(round(ratios[1] * n))
        split = np.array(["train"] * n, dtype=object)
        split[n_train:n_train + n_val] = "validation"
        split[n_train + n_val:] = "test"
        out["split"] = split
        out = out.drop(columns=["_d"])
        detail = {"cut_dates": {"train_end": str(dates.sort_values().iloc[n_train - 1].date()),
                                "validation_end": str(dates.sort_values().iloc[n_train + n_val - 1].date())}}
    else:
        gcol = "itinerary_group_id"
        grp = out.groupby(gcol, dropna=False).size()
        groups, sizes = grp.index.to_numpy(), grp.to_numpy()
        assignment = _greedy_group_split(groups, sizes, ratios, seed)
        mapping = {g: s for s, gs in assignment.items() for g in gs}
        out["split"] = out[gcol].map(mapping)
        detail = {"group_key": gcol, "seed": seed, "strategy_note":
                  "whole itineraries assigned to one split; ratios matched on row counts"}

    out = out.reset_index(drop=True)
    if out["split"].isna().any():
        raise AssertionError("split assignment left unassigned rows")
    return {"df": out, "strategy": strategy, "protocol": feas, **detail}


# ---------------------------------------------------------------------------
# audit
# ---------------------------------------------------------------------------
def _ks(a: pd.Series, b: pd.Series) -> dict[str, float]:
    a, b = a.dropna(), b.dropna()
    if len(a) < 30 or len(b) < 30:
        return {"statistic": float("nan"), "p_value": float("nan")}
    res = stats.ks_2samp(a, b)
    return {"statistic": round(float(res.statistic), 4), "p_value": float(f"{res.pvalue:.3e}")}


def split_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for split in ("train", "validation", "test"):
        sub = df[df["split"] == split]
        if sub.empty:
            continue
        rows.append({
            "split": split,
            "rows": len(sub),
            "row_pct": round(100 * len(sub) / len(df), 2),
            "distinct_itineraries": int(sub["itinerary_group_id"].nunique()),
            "distinct_routes": int(sub["route_id"].nunique()),
            "distinct_airlines": int(sub["airline"].nunique()),
            "days_left_min": int(sub["days_left"].min()),
            "days_left_max": int(sub["days_left"].max()),
            "days_left_distinct": int(sub["days_left"].nunique()),
            "price_median": round(float(sub[TARGET_COLUMN].median()), 2),
            "price_mean": round(float(sub[TARGET_COLUMN].mean()), 2),
            "price_std": round(float(sub[TARGET_COLUMN].std()), 2),
            "business_share_pct": round(100 * (sub["class"] == "Business").mean(), 2),
        })
    return pd.DataFrame(rows)


def audit(df: pd.DataFrame, feature_df: pd.DataFrame) -> dict[str, Any]:
    """Run every leakage check and return machine-readable results with PASS/FAIL/WARN status."""
    checks = []
    splits = {s: df[df["split"] == s] for s in ("train", "validation", "test")}

    # 1. group (itinerary) disjointness
    g = {s: set(sub["itinerary_group_id"]) for s, sub in splits.items()}
    overlaps = {
        "train_validation": len(g["train"] & g["validation"]),
        "train_test": len(g["train"] & g["test"]),
        "validation_test": len(g["validation"] & g["test"]),
    }
    checks.append({
        "check": "group_disjointness", "what": "no itinerary appears in two splits",
        "result": overlaps, "status": "PASS" if sum(overlaps.values()) == 0 else "FAIL",
        "severity": "critical",
    })
    if sum(overlaps.values()) != 0:
        raise AssertionError(f"itinerary leakage across splits: {overlaps}")

    # 2. target not a feature
    bad = [c for c in FEATURE_ALLOWLIST if c in FORBIDDEN_FEATURES]
    checks.append({
        "check": "target_and_forbidden_features", "what": "target/price-derived columns excluded from inputs",
        "result": {"forbidden_in_allowlist": bad, "target_in_allowlist": TARGET_COLUMN in FEATURE_ALLOWLIST},
        "status": "PASS" if not bad and TARGET_COLUMN not in FEATURE_ALLOWLIST else "FAIL",
        "severity": "critical",
    })

    # 3. exact duplicate feature vectors across splits
    feat_cols = [c for c in feature_df.columns if c in FEATURE_ALLOWLIST]
    if feat_cols:
        sig = feature_df[feat_cols].astype(str).agg("|".join, axis=1)
        tmp = pd.DataFrame({"sig": sig, "split": df["split"].to_numpy()})
        cross = tmp.groupby("sig")["split"].nunique()
        dup_cross = int((cross > 1).sum())
    else:
        dup_cross = 0
    checks.append({
        "check": "duplicate_feature_vectors_across_splits",
        "what": "identical input vectors appearing in more than one split",
        "result": {"duplicate_vectors_spanning_splits": dup_cross,
                   "note": "these are distinct rows (different row_id) with identical model inputs; "
                           "expected in a market where the same service is observed at several "
                           "booking windows at the same price"},
        "status": "WARN" if dup_cross > 0 else "PASS", "severity": "medium",
    })

    # 4. route / date group overlap (routes are intentionally shared; documents coverage)
    route_sets = {s: set(sub["route_id"]) for s, sub in splits.items()}
    route_overlap = {
        "routes_in_all_three": len(route_sets["train"] & route_sets["validation"] & route_sets["test"]),
        "routes_train_only": len(route_sets["train"] - route_sets["validation"] - route_sets["test"]),
        "routes_absent_from_train": len((route_sets["validation"] | route_sets["test"]) - route_sets["train"]),
    }
    checks.append({
        "check": "route_coverage", "what": "route overlap across splits (shared routes are required for "
                                           "comparable evaluation; unseen routes are reported separately)",
        "result": route_overlap, "status": "INFO", "severity": "info",
    })

    # 5. temporal leakage: is there a date to leak?
    checks.append({
        "check": "temporal_ordering", "what": "rows ordered by travel date so the future cannot leak backwards",
        "result": {"date_column_present": False,
                   "statement": "not applicable: the corpus has no travel-date column, so no temporal "
                                "ordering exists to enforce; this is recorded as a limitation, not a pass"},
        "status": "WARN", "severity": "high",
    })

    # 6. preprocessing leakage: nothing fitted here
    fitted = [c for c in feature_df.columns if c.endswith(("_encoded", "_scaled", "_target_enc"))]
    checks.append({
        "check": "preprocessing_fitted_on_full_data",
        "what": "no encoder/scaler fitted at dataset-build time",
        "result": {"fitted_columns_found": fitted},
        "status": "PASS" if not fitted else "FAIL", "severity": "critical",
    })

    # 7. distribution shift between splits
    shift = {}
    for a, b in (("train", "validation"), ("train", "test")):
        shift[f"{a}_vs_{b}"] = {
            "price_ks": _ks(splits[a][TARGET_COLUMN], splits[b][TARGET_COLUMN]),
            "days_left_ks": _ks(splits[a]["days_left"], splits[b]["days_left"]),
            "median_price_delta_pct": round(
                100 * (splits[b][TARGET_COLUMN].median() / splits[a][TARGET_COLUMN].median() - 1), 3),
            "class_share_delta_pp": round(
                100 * ((splits[b]["class"] == "Business").mean() - (splits[a]["class"] == "Business").mean()), 3),
        }
    checks.append({
        "check": "distribution_shift", "what": "train vs held-out similarity (KS statistic; p is "
                                               "uninformative at this sample size and is reported only for completeness)",
        "result": shift,
        "status": "PASS" if all(v["price_ks"]["statistic"] < 0.05 or np.isnan(v["price_ks"]["statistic"])
                                for v in shift.values()) else "WARN",
        "severity": "medium",
    })

    return {
        "checks": checks,
        "failed": [c["check"] for c in checks if c["status"] == "FAIL"],
        "warned": [c["check"] for c in checks if c["status"] == "WARN"],
        "passed": [c["check"] for c in checks if c["status"] == "PASS"],
        "summary": split_summary(df),
        "shift": shift,
    }
