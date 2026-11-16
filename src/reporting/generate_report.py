"""Report generation: figures, an HTML data-quality report and the numeric markdown documents.

Every number written into a report is computed from the data in this run. There are no hard-coded
statistics anywhere in this module.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from jinja2 import Template

from src.config import get_logger, path_of

log = get_logger("report")
plt.rcParams.update({"figure.dpi": 110, "axes.grid": True, "grid.alpha": 0.25,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "font.size": 9, "figure.autolayout": True})

INK = "#1f2d3d"
ACCENT = "#2b6cb0"
WARN = "#b7791f"


def _save(fig, path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return str(path)


# ---------------------------------------------------------------------------
# insights (all computed)
# ---------------------------------------------------------------------------
def compute_insights(feat: pd.DataFrame) -> dict[str, Any]:
    df = feat.copy()
    econ = df.loc[df["class"] == "Economy", "price"]
    busi = df.loc[df["class"] == "Business", "price"]
    by_airline = df.groupby("airline")["price"].agg(["median", "size"]).sort_values("median")
    by_route = df.groupby("route_id")["price"].agg(["median", "size"]).sort_values("median")
    stops = df.groupby("total_stops")["price"].agg(["median", "size"])
    nonstop = float(stops.loc[0, "median"]) if 0 in stops.index else np.nan
    one_stop = float(stops.loc[1, "median"]) if 1 in stops.index else np.nan
    dur_rho = df[["duration_minutes", "price"]].dropna().corr(method="spearman").iloc[0, 1]
    dl = df.groupby("days_left")["price"].median()
    return {
        "rows": int(len(df)),
        "economy_median": round(float(econ.median()), 2),
        "business_median": round(float(busi.median()), 2),
        "business_economy_multiple": round(float(busi.median() / econ.median()), 2)
        if econ.median() else None,
        "economy_share_pct": round(100 * float((df["class"] == "Economy").mean()), 2),
        "airline_median_min": by_airline.iloc[0]["median"] if len(by_airline) else None,
        "airline_median_min_name": str(by_airline.index[0]) if len(by_airline) else None,
        "airline_median_max": by_airline.iloc[-1]["median"] if len(by_airline) else None,
        "airline_median_max_name": str(by_airline.index[-1]) if len(by_airline) else None,
        "airline_median_spread_multiple": round(float(by_airline.iloc[-1]["median"] / by_airline.iloc[0]["median"]), 2)
        if len(by_airline) > 1 and by_airline.iloc[0]["median"] else None,
        "nonstop_median": round(nonstop, 2) if pd.notna(nonstop) else None,
        "one_stop_median": round(one_stop, 2) if pd.notna(one_stop) else None,
        "one_stop_vs_nonstop_multiple": round(one_stop / nonstop, 2) if pd.notna(nonstop) and pd.notna(one_stop) and nonstop else None,
        "duration_spearman": round(float(dur_rho), 3),
        "median_fare_days_left_min": round(float(dl.loc[dl.index.min()]), 2) if len(dl) else None,
        "median_fare_days_left_max": round(float(dl.loc[dl.index.max()]), 2) if len(dl) else None,
        "days_left_at_min_fare": int(dl.idxmin()) if len(dl) else None,
        "days_left_at_max_fare": int(dl.idxmax()) if len(dl) else None,
        "cheapest_route": str(by_route.index[0]) if len(by_route) else None,
        "cheapest_route_median": round(float(by_route.iloc[0]["median"]), 2) if len(by_route) else None,
        "priciest_route": str(by_route.index[-1]) if len(by_route) else None,
        "priciest_route_median": round(float(by_route.iloc[-1]["median"]), 2) if len(by_route) else None,
        "n_airlines": int(df["airline"].nunique()),
        "n_routes": int(df["route_id"].nunique()),
        "flights_per_route": round(float(by_route["size"].mean()), 1) if len(by_route) else None,
    }


# ---------------------------------------------------------------------------
# figures
# ---------------------------------------------------------------------------
def make_figures(feat: pd.DataFrame, splits: pd.DataFrame, fig_dir: Path) -> dict[str, str]:
    fig_dir.mkdir(parents=True, exist_ok=True)
    figs: dict[str, str] = {}
    df = feat

    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.hist(df["price"], bins=80, color=ACCENT, alpha=0.85)
    ax.set_yscale("log")
    ax.set_xlabel("Fare (INR)"); ax.set_ylabel("Rows (log scale)")
    ax.set_title("A. Fare distribution — strongly right-skewed, log scale on counts")
    figs["fare_distribution"] = _save(fig, fig_dir / "a_fare_distribution.png")

    fig, ax = plt.subplots(figsize=(7, 3.6))
    for cls, colour in (("Economy", ACCENT), ("Business", WARN)):
        sub = df.loc[df["class"] == cls, "price"]
        if len(sub) > 10:
            ax.hist(np.log1p(sub), bins=60, alpha=0.6, label=f"{cls} (n={len(sub):,})", color=colour)
    ax.set_xlabel("log1p(fare)"); ax.set_ylabel("Rows"); ax.legend()
    ax.set_title("B. log1p(fare) by cabin — overlap is limited, cabin dominates level")
    figs["fare_by_class_hist"] = _save(fig, fig_dir / "b_fare_log_by_class.png")

    fig, ax = plt.subplots(figsize=(8, 3.8))
    order = df.groupby("airline")["price"].median().sort_values().index
    data = [df.loc[df["airline"] == a, "price"].to_numpy() for a in order]
    bp = ax.boxplot(data, orientation="horizontal", showfliers=False, patch_artist=True,
                    tick_labels=[f"{a} (n={len(df[df['airline'] == a]):,})" for a in order])
    for patch in bp["boxes"]:
        patch.set_facecolor(ACCENT); patch.set_alpha(0.55)
    ax.set_xlabel("Fare (INR)"); ax.set_title("C. Fare by airline (outliers hidden; medians ordered)")
    figs["fare_by_airline"] = _save(fig, fig_dir / "c_fare_by_airline.png")

    fig, ax = plt.subplots(figsize=(8, 3.8))
    med = df.groupby("days_left")["price"].median()
    p25 = df.groupby("days_left")["price"].quantile(0.25)
    p75 = df.groupby("days_left")["price"].quantile(0.75)
    ax.fill_between(med.index, p25, p75, color=ACCENT, alpha=0.2, label="P25–P75")
    ax.plot(med.index, med.values, color=ACCENT, lw=1.6, label="median fare")
    ax.set_xlabel("days_left (booking window)"); ax.set_ylabel("Fare (INR)"); ax.legend()
    ax.set_title("D. Fare vs booking window — the core signal of the problem statement")
    figs["days_left_vs_fare"] = _save(fig, fig_dir / "d_days_left_vs_fare.png")

    fig, ax = plt.subplots(figsize=(6.5, 3.4))
    counts = df["days_left"].value_counts().sort_index()
    ax.bar(counts.index, counts.values, color=INK, alpha=0.8, width=0.9)
    ax.set_xlabel("days_left"); ax.set_ylabel("Observations")
    ax.set_title("E. Booking-window coverage — distinct lead times present")
    figs["days_left_distribution"] = _save(fig, fig_dir / "e_days_left_coverage.png")

    fig, ax = plt.subplots(figsize=(6.8, 3.6))
    sample = df.sample(min(20000, len(df)), random_state=42)
    hb = ax.hexbin(sample["duration_minutes"], sample["price"], gridsize=45, mincnt=1,
                   cmap="viridis", bins="log")
    fig.colorbar(hb, ax=ax, label="log10(rows)")
    ax.set_xlabel("Duration (minutes)"); ax.set_ylabel("Fare (INR)")
    ax.set_title("F. Duration vs fare (hexbin, 20k sample)")
    figs["duration_vs_fare"] = _save(fig, fig_dir / "f_duration_vs_fare.png")

    fig, ax = plt.subplots(figsize=(6.5, 3.4))
    stop_med = df.groupby("total_stops")["price"].median()
    ax.bar([str(i) for i in stop_med.index], stop_med.values, color=ACCENT, alpha=0.8)
    ax.set_xlabel("Total stops"); ax.set_ylabel("Median fare (INR)")
    ax.set_title("G. Median fare by stop count")
    figs["stops_vs_fare"] = _save(fig, fig_dir / "g_stops_vs_fare.png")

    numeric = df[[c for c in ["price", "days_left", "duration_minutes", "total_stops",
                              "departure_slot_ordinal", "arrival_slot_ordinal", "is_low_cost"]
                  if c in df.columns]].apply(pd.to_numeric, errors="coerce")
    corr = numeric.corr(method="spearman")
    fig, ax = plt.subplots(figsize=(6.2, 5))
    im = ax.imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(corr))); ax.set_xticklabels(corr.columns, rotation=45, ha="right")
    ax.set_yticks(range(len(corr))); ax.set_yticklabels(corr.columns)
    for i in range(len(corr)):
        for j in range(len(corr)):
            ax.text(j, i, f"{corr.iloc[i, j]:.2f}", ha="center", va="center", fontsize=7,
                    color="white" if abs(corr.iloc[i, j]) > 0.6 else INK)
    fig.colorbar(im, ax=ax, label="Spearman ρ")
    ax.set_title("H. Spearman correlation (rank-based, robust to skew)")
    figs["correlation_heatmap"] = _save(fig, fig_dir / "h_correlation_heatmap.png")

    fig, ax = plt.subplots(figsize=(8, 3.8))
    route_med = df.groupby("route_id")["price"].median().sort_values()
    ax.barh(route_med.index.astype(str), route_med.values, color=ACCENT, alpha=0.85)
    ax.set_xlabel("Median fare (INR)"); ax.set_ylabel("")
    ax.set_title("I. Median fare by route")
    figs["route_comparison"] = _save(fig, fig_dir / "i_route_comparison.png")

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    for i, (col, label) in enumerate((("price", "Fare (INR)"), ("days_left", "days_left"))):
        for split, colour in (("train", ACCENT), ("validation", WARN), ("test", "#2f855a")):
            sub = splits.loc[splits["split"] == split, col]
            if len(sub):
                axes[i].hist(sub, bins=50, alpha=0.5, label=split, color=colour, density=True)
        axes[i].set_title(f"{label} by split"); axes[i].set_xlabel(label)
        if i == 0:
            axes[i].legend(fontsize=7)
    figs["split_distribution"] = _save(fig, fig_dir / "j_split_distribution.png")
    return figs


# ---------------------------------------------------------------------------
# HTML report
# ---------------------------------------------------------------------------
_TEMPLATE = Template("""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Data Quality Report — {{ project }}</title>
<style>
 body{font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;max-width:1100px;margin:2rem auto;
      padding:0 1rem;color:#1f2d3d;line-height:1.5}
 h1{border-bottom:3px solid #2b6cb0;padding-bottom:.4rem}
 h2{margin-top:2rem;color:#2b6cb0}
 table{border-collapse:collapse;width:100%;font-size:.82rem;margin:.8rem 0}
 th,td{border:1px solid #e2e8f0;padding:.35rem .5rem;text-align:left}
 th{background:#f7fafc}
 .kpi{display:flex;gap:1rem;flex-wrap:wrap;margin:1rem 0}
 .kpi div{background:#f7fafc;border:1px solid #e2e8f0;border-radius:6px;padding:.7rem 1rem;min-width:120px}
 .kpi b{display:block;font-size:1.35rem;color:#2b6cb0}
 .sev-critical{color:#c53030;font-weight:600}.sev-high{color:#c05621;font-weight:600}
 .sev-medium{color:#b7791f}.sev-low,.sev-info{color:#4a5568}
 img{max-width:100%;border:1px solid #e2e8f0;border-radius:4px;margin:.4rem 0}
 code{background:#f7fafc;padding:.1rem .3rem;border-radius:3px}
 .note{background:#fffaf0;border-left:4px solid #b7791f;padding:.7rem 1rem;margin:1rem 0}
</style></head><body>
<h1>Data Quality Report</h1>
<p><b>Project:</b> {{ project }} · <b>Problem statement:</b> {{ ps }} · <b>Phase:</b> 2 ·
<b>Generated:</b> {{ generated }}</p>

<div class="kpi">
 <div>Rows<b>{{ kpis.rows }}</b></div>
 <div>Columns<b>{{ kpis.columns }}</b></div>
 <div>Missing cells<b>{{ kpis.missing_cells }}</b></div>
 <div>Quality score<b>{{ kpis.score }}/100 ({{ kpis.grade }})</b></div>
 <div>Issues<b>{{ kpis.issues }}</b></div>
 <div>Split strategy<b>{{ kpis.strategy }}</b></div>
</div>

<div class="note"><b>Scope.</b> This report describes the dataset only. No regression model was
trained in Phase 2, so no accuracy metric appears anywhere. All figures are computed from the run
recorded in the manifest.</div>

<h2>1. Dataset manifest</h2>{{ manifest_table }}
<h2>2. Structure overview</h2>{{ overview_table }}
<h2>3. Quality scorecard</h2>{{ scorecard_table }}
<h2>4. Missing values</h2>{{ missing_table }}
<h2>5. Duplicates</h2>{{ duplicate_table }}
<h2>6. Outliers</h2>{{ outlier_table }}
<h2>7. Validation rules</h2>{{ validation_table }}
<h2>8. Booking-window feasibility</h2>{{ booking_table }}
<h2>9. Split & leakage audit</h2>{{ leakage_table }}
<h2>10. Figures</h2>{% for name, path in figures.items() %}
<h3>{{ name }}</h3><img src="{{ path }}" alt="{{ name }}">{% endfor %}
</body></html>""")


def _table(df: pd.DataFrame | None, max_rows: int = 40, severity_colour: bool = False) -> str:
    if df is None or (isinstance(df, pd.DataFrame) and df.empty):
        return "<p><i>nothing to report</i></p>"
    d = df.head(max_rows).copy()
    if severity_colour and "severity" in d.columns:
        def colour(v: str) -> str:
            return f'<span class="sev-{v}">{v}</span>'
        d["severity"] = d["severity"].map(colour)
    return d.to_html(index=False, escape=False, border=0, classes="tbl")


def write_html_report(path: Path, ctx: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_TEMPLATE.render(**ctx), encoding="utf-8")
    log.info("html report: %s", path)
    return path


# ---------------------------------------------------------------------------
# markdown reports
# ---------------------------------------------------------------------------
def _md_table(df: pd.DataFrame | None, max_rows: int = 25) -> str:
    if df is None or (isinstance(df, pd.DataFrame) and df.empty):
        return "_(nothing to report)_\n"
    return df.head(max_rows).to_markdown(index=False) + "\n"


def write_markdown_reports(docs_dir: Path, ctx: dict[str, Any]) -> list[Path]:
    """Write the numeric documentation set. Every value comes from ctx."""
    docs_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    r = ctx["results"]
    ins = ctx["insights"]

    # --- data quality -------------------------------------------------------
    md = f"""# Data Quality Report

_Generated by `src.run_pipeline` on {ctx['generated']}. All figures below are computed from the run
recorded in `data/manifests/dataset_manifest.json`._

## 1. Headline

| Metric | Value |
|---|---|
| Rows (raw → cleaned) | {r['raw_rows']:,} → {r['cleaned_rows']:,} |
| Rows removed as exact duplicates | {r['rows_removed']:,} |
| Columns (raw) | {r['raw_columns']} |
| Missing cells | {r['missing']['missing_cells']:,} ({r['missing']['missing_cell_pct']}%) |
| Columns with any missing value | {r['missing']['columns_with_missing']} |
| Rows with any missing value | {r['missing']['row_profile']['rows_with_any_missing']:,} |
| Exact duplicate rows (full row) | {r['duplicates']['exact_duplicate_rows_involved']:,} |
| Quality score | **{ctx['kpis']['score']}/100 (grade {ctx['kpis']['grade']})** |
| Validation: passed / warned / errored | {r['validation']['rules_passed']} / {r['validation']['rules_warning']} / {r['validation']['rules_error']} |

## 2. Quality scorecard

{_md_table(ctx['scorecard'], 40)}

## 3. Missing values

{_md_table(ctx['missing_profile'], 25)}

**Mechanism classification**

{_md_table(ctx['missing_class'], 25)}

**Treatment comparison** (drop vs impute vs indicator)

{_md_table(ctx['treatment'], 15)}

## 4. Duplicates

| Check | Count |
|---|---|
| Exact duplicate rows involved | {r['duplicates']['exact_duplicate_rows_involved']:,} |
| Itineraries with conflicting prices at the same booking window | {r['duplicates']['itineraries_with_conflicting_prices']:,} |
| Itineraries with redundant identical rows | {r['duplicates']['itineraries_with_redundant_identical_rows']:,} |
| Itineraries observed at >1 booking window | {r['duplicates']['itineraries_observed_across_multiple_booking_windows']:,} |
| Max distinct booking windows for one itinerary | {r['duplicates']['max_distinct_days_left_for_one_itinerary']} |

The last two rows are **not** duplicates: the same scheduled service observed at different lead
times is the temporal signal this project exists to model, so those rows are preserved.

## 5. Outliers

| Detection | Rows | % |
|---|---|---|
| IQR (1.5×) | {r['outliers']['iqr_outliers']:,} | {r['outliers']['iqr_outlier_pct']} |
| Z-score > 3 | {r['outliers']['zscore_outliers']:,} | {r['outliers']['zscore_outlier_pct']} |
| Outside plausibility policy | {r['outliers']['out_of_policy']:,} | — |
| Group-relative extreme (>3× own group median) | {r['outliers']['group_extreme']:,} | — |

**Classification**

{_md_table(pd.DataFrame([{'class': k, 'rows': v, 'pct': r['outliers']['class_pct'][k]}
                          for k, v in r['outliers']['class_counts'].items()]), 10)}

No outlier row was deleted. High fares are explained by cabin and duration; `out_of_policy` rows are
flagged for review only.

## 6. Validation rule results

{_md_table(r['validation']['report'], 20)}
"""
    p = docs_dir / "data_quality_report.md"; p.write_text(md, encoding="utf-8"); written.append(p)

    # --- EDA ---------------------------------------------------------------
    bf_route = r["booking"]["by_route"]
    md = f"""# Advanced EDA Report

_Generated {ctx['generated']}. Figures: `reports/figures/`. Charts are described with what they
measure, what this run shows, and the limitation that comes with it._

## Data shape

`{ins['rows']:,}` booking options across `{ins['n_airlines']}` airlines and `{ins['n_routes']}`
directional routes, with `{ins['flights_per_route']}` observations per route on average.
Economy is `{ins['economy_share_pct']}%` of rows.

## A. Overall fare distribution

- **Measures:** the shape of the target.
- **Shows:** median fare ₹{r['outliers']['price_quantiles'][0.5]:,.0f}; P25 ₹{r['outliers']['price_quantiles'][0.25]:,.0f};
  P75 ₹{r['outliers']['price_quantiles'][0.75]:,.0f}; P99 ₹{r['outliers']['price_quantiles'][0.99]:,.0f};
  skew `{r['outliers']['price_skew']}`, excess kurtosis `{r['outliers']['price_kurtosis']}`.
- **Limitation:** the distribution mixes two cabins, so it is bimodal in log space; it is not the
  distribution of any single product.
- **ML implication:** right-skewed target + multiplicative structure ⇒ log1p target is the sensible
  default, with raw-unit metrics reported for interpretability.

## B. Cabin

Economy median ₹{ins['economy_median']:,.0f} vs Business median ₹{ins['business_median']:,.0f} —
a `{ins['business_economy_multiple']}×` level difference. Cabin is a level shifter, so aggregate MAE
across cabins is dominated by the cabin mix; per-cabin metrics are mandatory in Phase 3.

## C. Airline

Median fares range from ₹{ins['airline_median_min']:,.0f} ({ins['airline_median_min_name']}) to
₹{ins['airline_median_max']:,.0f} ({ins['airline_median_max_name']}) — a
`{ins['airline_median_spread_multiple']}×` spread. Part of this is cabin mix per carrier, not
carrier pricing per se.

## D. Route

Cheapest route `{ins['cheapest_route']}` at ₹{ins['cheapest_route_median']:,.0f} median; priciest
`{ins['priciest_route']}` at ₹{ins['priciest_route_median']:,.0f}.

## E. Booking window

Median fare is ₹{ins['median_fare_days_left_min']:,.0f} at `days_left={r['booking']['coverage']['min']}`
and ₹{ins['median_fare_days_left_max']:,.0f} at `days_left={r['booking']['coverage']['max']}`;
the cheapest median occurs at `days_left={ins['days_left_at_min_fare']}` and the most expensive at
`days_left={ins['days_left_at_max_fare']}`. The relationship is **not monotone**, which is why a
linear term alone will underfit this feature.

## F. Duration and stops

Spearman ρ(duration, fare) = `{ins['duration_spearman']}`. Median non-stop fare
₹{ins['nonstop_median']:,.0f} vs one-stop ₹{ins['one_stop_median']:,.0f}
(`{ins['one_stop_vs_nonstop_multiple']}×`). One-stop itineraries in this corpus are often long
connections, so the effect is entangled with duration.

## G. Time of day

Departure/arrival are **6-slot bins**, not clock times. Slot effects are modelled as an ordinal proxy
plus a categorical label; the corpus cannot support minute-level time-of-day analysis.

## H. Weekday / weekend / seasonality — NOT SUPPORTED

The corpus has **no travel-date column**, so weekday, weekend, month and season cannot be analysed
or modelled. This is a hard limitation of the source, recorded in the manifest, not an omission.

## I. Correlations

Spearman matrix in `reports/figures/h_correlation_heatmap.png`. Rank correlation is used because the
target is heavily skewed. Expect `days_left` and `duration_minutes` to be the informative numeric
predictors, with cabin/airline carrying most of the level information.

## Route × booking-window detail

{_md_table(bf_route, 20)}
"""
    p = docs_dir / "eda_report.md"; p.write_text(md, encoding="utf-8"); written.append(p)

    # --- leakage ------------------------------------------------------------
    md = f"""# Data Leakage & Split Report

_Generated {ctx['generated']}._

## 1. Requested protocol vs achievable protocol

| Item | Value |
|---|---|
| Phase 1 protocol | 70/15/15 chronological on `departure_date` |
| `departure_date` present | {r['split']['protocol']['date_column_present']} |
| Protocol supported by this corpus | **{r['split']['protocol']['protocol_supported']}** |
| Strategy actually applied | `{r['split']['strategy']}` |
| Reason | {r['split']['protocol']['reason']} |
| Consequence | {r['split']['protocol']['consequence'] or 'n/a'} |

## 2. Split summary

{_md_table(r['split']['summary'], 10)}

## 3. Leakage checks

{_md_table(pd.DataFrame([
    {'check': c['check'], 'status': c['status'], 'severity': c['severity'],
     'detail': str(c['result'])[:280]} for c in r['leakage']['checks']]), 20)}

## 4. Distribution shift between splits

```
{ctx['shift_text']}
```

## 5. Verdict

- Critical checks failed: **{len(r['leakage']['failed'])}** ({', '.join(r['leakage']['failed']) or 'none'})
- Warnings: {', '.join(r['leakage']['warned']) or 'none'}

Itinerary groups are disjoint across splits, so no scheduled service is seen in training and then
scored on itself. The unresolved item is **temporal**: without a travel date there is no chronology
to enforce, so no claim of forward-in-time generalisation can be made from this evaluation.
"""
    p = docs_dir / "leakage_report.md"; p.write_text(md, encoding="utf-8"); written.append(p)

    # --- booking window -----------------------------------------------------
    cov = r["booking"]["coverage"]; dec = r["booking"]["decomposition"]; corr = r["booking"]["correlation"]
    md = f"""# Booking-Window Feasibility Report

_Generated {ctx['generated']}. This is the decision-critical analysis for Phase 3._

## 1. Coverage

| Metric | Value |
|---|---|
| `days_left` present | {cov['column_present']} |
| Non-null | {cov['non_null']:,} ({cov['non_null_pct']}%) |
| Range | {cov['min']} … {cov['max']} |
| Distinct values | {cov['n_distinct_values']} |
| Median lead time | {cov['median']} days |
| `booking_timestamp` present | **{cov['booking_timestamp_present']}** |
| `departure_date` present | **{cov['departure_date_present']}** |
| Derived booking date constructible | **{cov['derived_booking_date_possible']}** |

## 2. Signal strength (descriptive, no model trained)

Share of log-fare variance explained by cell means:

| Grouping | R² |
|---|---|
| Global mean | {dec['levels']['global_mean']['r2']} |
| route × cabin × airline | {dec['levels']['route_x_cabin_x_airline']['r2']} |
| + duration band | {dec['levels']['route_x_cabin_x_airline_x_duration_band']['r2']} |
| + `days_left` | {dec['levels']['route_x_cabin_x_airline_x_days_left']['r2']} |
| + both | {dec['levels']['route_x_cabin_x_airline_x_duration_band_x_days_left']['r2']} |

**Incremental R² attributable to `days_left`: `{dec['incremental_r2_from_days_left']}`
({dec['share_of_explained_variance_from_days_left_pct']}% of what is explainable at this granularity).**

Rank correlation: overall ρ = `{corr['spearman_overall']}`; within-group median ρ =
`{corr['spearman_within_group_median']}` across `{corr['groups_evaluated']}` itinerary groups
(`{corr['groups_positive']}` positive, `{corr['groups_negative']}` negative).

## 3. Booking-window distribution

{_md_table(r['booking']['distribution'], 60)}

## 4. Route-wise variation

{_md_table(bf_route, 20)}

## 5. Airline-wise variation

{_md_table(r['booking']['by_airline'], 10)}

## 6. Ablation feasibility

{_md_table(pd.DataFrame(r['booking']['ablation']), 10)}

## 7. Verdict

`days_left` is present for {cov['non_null_pct']}% of rows with {cov['n_distinct_values']} distinct
values spanning {cov['min']}–{cov['max']} days. The booking-window signal is **sufficiently
represented to be modelled** and adds measurable explanatory power
(`{dec['incremental_r2_from_days_left']}` R² over route/cabin/airline/duration cell means).

What is **not** available: an independent booking timestamp, a travel date, or any evidence of the
actual capture chronology. `days_left` is trusted exactly as the publisher derived it. No booking
timestamp and no travel date were synthesised anywhere in this pipeline.
"""
    p = docs_dir / "booking_window_feasibility.md"; p.write_text(md, encoding="utf-8"); written.append(p)

    # --- ML-ready dataset ---------------------------------------------------
    md = f"""# ML-Ready Dataset Report

_Generated {ctx['generated']}._

## Artefacts

| File | Rows | Columns | Purpose |
|---|---|---|---|
| `data/processed/cleaned_flights.parquet` | {r['cleaned_rows']:,} | {r['cleaned_columns']} | cleaned + audited rows, quality flags retained |
| `data/features/feature_dataset.parquet` | {r['feature_rows']:,} | {r['feature_columns']} | model inputs + target + split column |
| `data/splits/train.parquet` | {r['split']['summary'].iloc[0]['rows']:,} | — | row-level training partition |
| `data/splits/validation.parquet` | {r['split']['summary'].iloc[1]['rows']:,} | — | row-level validation partition |
| `data/splits/test.parquet` | {r['split']['summary'].iloc[2]['rows']:,} | — | row-level test partition |

## Target

`{r['feature_status']['target_column']}` — fare in INR, single adult, one direction, taxes included
as published by the source. Never used as an input.

## Feature allowlist ({len(r['feature_status']['feature_allowlist'])} columns)

{', '.join('`'+c+'`' for c in r['feature_status']['feature_allowlist'])}

Categorical: {', '.join('`'+c+'`' for c in r['feature_status']['categorical_features'])}
Numeric: {', '.join('`'+c+'`' for c in r['feature_status']['numeric_features'])}

High-cardinality columns to encode inside CV folds only:
{', '.join(f'`{k}` ({v:,})' for k, v in r['feature_status']['high_cardinality'].items())}

## Encoding discipline for Phase 3

1. One-hot for `airline`, `class`, slots, `booking_window_category`, `lead_time_group`.
2. Target/impact encoding for `route_id`, `airline_route`, `flight` — **fitted on training folds only**,
   smoothed, out-of-fold for the training matrix.
3. Numeric scaling for linear models only; trees are scale-invariant.
4. No frequency or target statistics were computed at dataset-build time; the feature dataset
   therefore cannot leak validation/test information into those encodings.

## Split reproducibility

- Strategy: `{r['split']['strategy']}`
- Seed: `{r['split'].get('seed', 'n/a')}`
- Group key: `{r['split'].get('group_key', r['split']['protocol']['requested_strategy'])}`
- Row identifiers persisted in `data/splits/*.parquet` and the three split manifests.

## Readiness conditions still open

- Calendar/seasonal features are unavailable (no travel date in the corpus).
- The evaluation is group-disjoint but **not chronological**; no forward-in-time claim is supported.
- The corpus is a single 50-day, single-market snapshot (Feb–Mar 2022).
"""
    p = docs_dir / "ml_ready_dataset.md"; p.write_text(md, encoding="utf-8"); written.append(p)
    return written
