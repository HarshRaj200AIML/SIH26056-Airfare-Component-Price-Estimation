"""Missing-value analysis: column/row statistics, patterns, classification and treatment comparison.

Nothing is imputed automatically. The module *quantifies* the consequences of each treatment so the
choice can be justified per column, and it distinguishes missing data from columns that are absent
by design (e.g. a travel date the source never published).
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

# Columns whose *absence from the source* is structural, not a data-collection failure.
STRUCTURAL_ABSENT = {
    "departure_date": "The corpus has no per-row travel date column at all (not missing values "
                      "within a column, but an absent column).",
    "booking_timestamp": "No capture timestamp is published with the corpus.",
    "source_airport": "Corpus is city-level only; airport granularity was never collected.",
}


def column_profile(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    n = len(df)
    for col in df.columns:
        s = df[col]
        n_missing = int(s.isna().sum())
        rows.append({
            "column": col,
            "dtype": str(s.dtype),
            "non_null": int(s.notna().sum()),
            "missing": n_missing,
            "missing_pct": round(100.0 * n_missing / n, 4) if n else 0.0,
            "unique_non_null": int(s.nunique(dropna=True)),
            "sample_values": "; ".join(map(str, s.dropna().unique()[:3])),
        })
    return pd.DataFrame(rows).sort_values("missing_pct", ascending=False).reset_index(drop=True)


def row_profile(df: pd.DataFrame) -> dict[str, Any]:
    per_row = df.isna().sum(axis=1)
    return {
        "rows": int(len(df)),
        "rows_with_any_missing": int((per_row > 0).sum()),
        "rows_with_any_missing_pct": round(100.0 * (per_row > 0).mean(), 4) if len(df) else 0.0,
        "max_missing_in_a_row": int(per_row.max()) if len(df) else 0,
        "distribution": {str(k): int(v) for k, v in per_row.value_counts().sort_index().items()},
    }


def missing_patterns(df: pd.DataFrame, max_patterns: int = 20) -> pd.DataFrame:
    """Group rows by their exact missingness signature (which columns are null)."""
    if df.empty:
        return pd.DataFrame(columns=["pattern", "rows", "pct"])
    mask = df.isna()
    sig = mask.apply(lambda r: "|".join(mask.columns[r.to_numpy()]) or "<none>", axis=1)
    counts = sig.value_counts().head(max_patterns)
    return (
        pd.DataFrame({"pattern": counts.index, "rows": counts.to_numpy()})
        .assign(pct=lambda d: (100.0 * d["rows"] / len(df)).round(4))
        .reset_index(drop=True)
    )


def classify_missingness(df: pd.DataFrame) -> pd.DataFrame:
    """Assign a missingness mechanism per column with an explicit rationale."""
    rows = []
    for col in df.columns:
        n_missing = int(df[col].isna().sum())
        if col in STRUCTURAL_ABSENT:
            mechanism, note = "structural", STRUCTURAL_ABSENT[col]
        elif n_missing == 0:
            mechanism, note = "none", "no missing values observed in the corpus"
        elif n_missing / len(df) > 0.9:
            mechanism, note = "data_collection_failure", "column is almost entirely empty"
        elif df[col].dtype.kind in "if" and n_missing:
            mechanism, note = "unknown", "sparse numeric gaps; mechanism cannot be established from this corpus"
        else:
            mechanism, note = "random_or_unknown", "gaps without an observable generating mechanism"
        rows.append({"column": col, "missing": n_missing,
                     "missing_pct": round(100.0 * n_missing / len(df), 4),
                     "mechanism": mechanism, "rationale": note})
    absent = [{"column": c, "missing": "n/a (column absent)", "missing_pct": "n/a",
               "mechanism": "structural", "rationale": note}
              for c, note in STRUCTURAL_ABSENT.items() if c not in df.columns]
    return pd.DataFrame(rows + absent)


def treatment_comparison(df: pd.DataFrame, columns: list[str] | None = None) -> pd.DataFrame:
    """Compare dropping / median-imputing / indicator-flagging for each column with gaps.

    Reports the row cost and the resulting shift in the column distribution, so the decision is
    evidence-based rather than a default.
    """
    cols = columns or [c for c in df.columns if df[c].isna().any()]
    rows = []
    for col in cols:
        n_missing = int(df[col].isna().sum())
        if n_missing == 0:
            continue
        observed = df[col].dropna()
        numeric = pd.api.types.is_numeric_dtype(observed) and len(observed) > 0
        median = float(observed.median()) if numeric else None
        rows.append({
            "column": col,
            "missing": n_missing,
            "missing_pct": round(100.0 * n_missing / len(df), 4),
            "option_drop_rows": f"loses {n_missing} rows ({100.0 * n_missing / len(df):.3f}%)",
            "option_median_impute": f"median={median:.2f}; injects {n_missing} identical values"
            if numeric else "not applicable (non-numeric)",
            "option_missing_indicator": "adds is_missing flag; keeps all rows; model can learn the gap",
            "recommendation": "indicator + model-native handling (do not impute the target column)"
            if numeric else "indicator or explicit 'unknown' category",
        })
    return pd.DataFrame(rows)


def summarise(df: pd.DataFrame) -> dict[str, Any]:
    prof = column_profile(df)
    return {
        "rows": int(len(df)),
        "columns": int(df.shape[1]),
        "total_cells": int(df.size),
        "missing_cells": int(df.isna().sum().sum()),
        "missing_cell_pct": round(100.0 * df.isna().sum().sum() / df.size, 4) if df.size else 0.0,
        "columns_with_missing": int((df.isna().sum() > 0).sum()),
        "worst_column": prof.iloc[0]["column"] if not prof.empty else None,
        "worst_column_pct": float(prof.iloc[0]["missing_pct"]) if not prof.empty else 0.0,
        "row_profile": row_profile(df),
    }
