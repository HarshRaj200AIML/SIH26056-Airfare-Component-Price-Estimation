"""Reusable dataset profiling: dimensions, dtypes, categorical and numeric summaries, quality scorecard."""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}


def overview(df: pd.DataFrame, cfg: dict, dataset_name: str) -> pd.DataFrame:
    rows = [{
        "dataset": dataset_name,
        "rows": len(df),
        "columns": df.shape[1],
        "memory_mb": round(df.memory_usage(deep=True).sum() / 1e6, 2),
        "numeric_columns": int(sum(pd.api.types.is_numeric_dtype(df[c]) for c in df.columns)),
        "categorical_columns": int(sum((not pd.api.types.is_numeric_dtype(df[c])) and (not pd.api.types.is_datetime64_any_dtype(df[c])) for c in df.columns)),
        "datetime_columns": int(sum(pd.api.types.is_datetime64_any_dtype(df[c]) for c in df.columns)),
        "total_cells": int(df.size),
        "missing_cells": int(df.isna().sum().sum()),
        "duplicate_rows_full": int(df.duplicated().sum()),
        "expected_row_count_reported": cfg["datasets"]["primary"].get("expected_row_count_reported"),
    }]
    return pd.DataFrame(rows)


def categorical_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    n = len(df)
    for col in df.columns:
        s = df[col]
        if pd.api.types.is_numeric_dtype(s) or pd.api.types.is_datetime64_any_dtype(s):
            continue
        vc = s.value_counts(dropna=False)
        top = vc.head(1)
        rows.append({
            "column": col,
            "n_unique": int(s.nunique(dropna=True)),
            "top_value": str(top.index[0]) if len(top) else None,
            "top_value_count": int(top.iloc[0]) if len(top) else 0,
            "top_value_pct": round(100 * float(top.iloc[0]) / n, 3) if len(top) and n else 0.0,
            "rare_categories_lt_1pct": int((vc / n < 0.01).sum()),
            "missing": int(s.isna().sum()),
        })
    return pd.DataFrame(rows).sort_values("n_unique", ascending=False).reset_index(drop=True)


def numerical_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for col in df.columns:
        s = pd.to_numeric(df[col], errors="coerce")
        if s.notna().sum() == 0:
            continue
        if not pd.api.types.is_numeric_dtype(df[col]):
            continue
        q = s.quantile([0.01, 0.25, 0.5, 0.75, 0.99])
        rows.append({
            "column": col, "count": int(s.notna().sum()), "mean": round(float(s.mean()), 4),
            "std": round(float(s.std()), 4), "min": float(s.min()), "p01": q.loc[0.01],
            "p25": q.loc[0.25], "median": q.loc[0.5], "p75": q.loc[0.75], "p99": q.loc[0.99],
            "max": float(s.max()), "skew": round(float(s.skew()), 4),
            "kurtosis": round(float(s.kurt()), 4), "zeros": int((s == 0).sum()),
            "negatives": int((s < 0).sum()),
        })
    return pd.DataFrame(rows).round(3)


def outlier_iqr_table(df: pd.DataFrame, column: str) -> pd.DataFrame:
    s = pd.to_numeric(df[column], errors="coerce").dropna()
    q1, q3 = s.quantile([0.25, 0.75])
    iqr = q3 - q1
    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return pd.DataFrame([{
        "column": column, "q1": q1, "q3": q3, "iqr": iqr, "lower_bound": lo, "upper_bound": hi,
        "n_below": int((s < lo).sum()), "n_above": int((s > hi).sum()),
        "pct_outside": round(100 * float(((s < lo) | (s > hi)).mean()), 4),
    }])


def quality_scorecard(issues: list[dict[str, Any]]) -> pd.DataFrame:
    """Turn collected issues into a scored scorecard with an overall grade."""
    df = pd.DataFrame(issues)
    if df.empty:
        return pd.DataFrame(columns=["issue_id", "column", "records_affected", "pct_affected",
                                     "severity", "recommended_treatment"])
    df = df.copy()
    df["issue_id"] = [f"IQ-{i:03d}" for i in range(1, len(df) + 1)]
    df["severity_rank"] = df["severity"].map(SEVERITY_ORDER).fillna(4).astype(int)
    df = df.sort_values(["severity_rank", "pct_affected"], ascending=[True, False]).reset_index(drop=True)
    weight = {"critical": 25, "high": 12, "medium": 5, "low": 2, "info": 0}
    penalty = sum(weight.get(s, 0) for s in df["severity"])
    df.attrs["score"] = max(0, 100 - penalty)
    df.attrs["grade"] = ("A" if penalty <= 10 else "B" if penalty <= 30 else
                         "C" if penalty <= 60 else "D")
    return df.drop(columns=["severity_rank"])


def scorecard_summary(scorecard: pd.DataFrame) -> dict[str, Any]:
    return {
        "score": scorecard.attrs.get("score", 100),
        "grade": scorecard.attrs.get("grade", "A"),
        "issues": int(len(scorecard)),
        "by_severity": scorecard["severity"].value_counts().to_dict() if not scorecard.empty else {},
    }


def corrupt_cells(df: pd.DataFrame) -> pd.DataFrame:
    """Flag cells whose string form looks like a placeholder / sentinel value."""
    sentinels = {"", "na", "n/a", "nan", "null", "none", "unknown", "-", "--", "?", "0.0.0"}
    rows = []
    for col in df.columns:
        s = df[col]
        if pd.api.types.is_numeric_dtype(s) or pd.api.types.is_datetime64_any_dtype(s):
            continue
        lowered = s.astype(str).str.strip().str.lower()
        n = int(lowered.isin(sentinels).sum())
        if n:
            rows.append({"column": col, "sentinel_like_cells": n, "examples": ", ".join(
                sorted(set(lowered[lowered.isin(sentinels)]))[:5])})
    return pd.DataFrame(rows)
