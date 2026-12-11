"""Smart Fare Calendar: one itinerary, many booking windows.

The service varies exactly one model input — `days_left` — and reuses `ModelService.predict` for every
window, so a calendar row is by construction the same number `/predict` returns for that window. There
is no second model load, no duplicated feature engineering and no internal HTTP call: the only entry
point to the Phase 3 artefact remains `ModelService`.

Ranking and summary live in pure functions at the top of this module so the arithmetic can be tested
without a model, a database or a web request - the same split Phase 10 used for `decision_engine`.

What the calendar must never do
-------------------------------
* invent a departure date — the corpus has no date column, only "days before departure";
* claim weekday, month, season, holiday or festival effects (`date_effects_available` is literally
  False in the response);
* attach a probability to a fare drop, or call the lowest window "the best day to book";
* hide a wide interval: every window keeps its own conformal band, however unhelpful.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any, Literal

from backend.app.core.config import Settings
from backend.app.core.logging import get_logger
from backend.app.schemas.fare_calendar import (
    SUPPORTED_DAYS_LEFT_MAX,
    SUPPORTED_DAYS_LEFT_MIN,
    CalendarProvenance,
    CalendarSummary,
    CalendarWindow,
    FareCalendarRequest,
    FareCalendarResponse,
)
from backend.app.schemas.response import FareEstimate, ModelRef
from backend.app.services.model_service import ModelService

log = get_logger("calendar")

#: Windows used when the caller omits `days_left`. Spread across the model's supported 1–49 range so
#: the comparison covers short-notice and advance booking without ever leaving the trained support.
DEFAULT_WINDOWS: tuple[int, ...] = (1, 7, 14, 21, 28, 35, 42, 49)

#: Confidence tiers, identical to `decision_engine` so the two features never disagree about what
#: "low confidence" means. Relative half-width = (upper - lower) / 2 / estimate.
CONFIDENCE_HIGH_MAX = 0.15
CONFIDENCE_MEDIUM_MAX = 0.30

#: A span smaller than this share of the lowest estimate is treated as noise rather than a ranking
#: worth acting on. Non-overlapping intervals alone can still be a ~1 % gap on a narrow band.
MEANINGFUL_SPAN_PCT = 5.0

RANKING_METHOD = "ascending model estimate; ties broken by smaller days_left"

METHODOLOGY = (
    "Each window is a separate call to the same served model with identical itinerary inputs and only "
    "days_left changed. The point estimate and the split-conformal (Mondrian-by-cabin) bounds are "
    "returned untouched, so every row equals the /predict response for that booking window. Windows "
    "are ranked by ascending estimate (ties: smaller days_left); a ranking is only called meaningful "
    f"when no other window's interval overlaps the lowest window's interval and the span is at least "
    f"{MEANINGFUL_SPAN_PCT:.0f} % of the lowest estimate."
)

LIMITATIONS: tuple[str, ...] = (
    "Estimates come from a model trained on historical fares; they are not live airline quotations "
    "and not a forecast of future prices.",
    "The training corpus has no departure date or booking timestamp, so weekday, month, season, "
    "holiday and festival effects are not modelled — the axis is days before departure only.",
    "Only days_left differs between windows; every other input is identical, so all differences come "
    "from that single feature.",
    "Bounds are split-conformal model-error bands (80 % nominal coverage, measured on the Phase 3 test "
    "split), not a guaranteed fare range; a wide band means the model cannot separate that window.",
    "The lowest window is the lowest model estimate among the windows compared here. It is not "
    "guaranteed to be the cheapest day to book, and no fare-drop probability is produced.",
    f"The model supports days_left between {SUPPORTED_DAYS_LEFT_MIN} and {SUPPORTED_DAYS_LEFT_MAX} "
    "days; other booking windows are rejected rather than extrapolated.",
)


# --------------------------------------------------------------------------- pure helpers
def confidence_for(band: tuple[float, float, float] | None) -> str:
    """Tier from a (estimate, lower, upper) triple, matching the advisor's thresholds."""
    if band is None:
        return "unknown"
    estimate, lower, upper = band
    if estimate <= 0:
        return "unknown"
    relative_half_width = (upper - lower) / 2.0 / estimate
    if relative_half_width <= CONFIDENCE_HIGH_MAX:
        return "high"
    if relative_half_width <= CONFIDENCE_MEDIUM_MAX:
        return "medium"
    return "low"


def intervals_overlap(a: CalendarWindow, b: CalendarWindow) -> bool:
    """True when two conformal bands intersect (or when either is missing, conservatively)."""
    if a.lower_bound is None or a.upper_bound is None:
        return True
    if b.lower_bound is None or b.upper_bound is None:
        return True
    return not (a.upper_bound < b.lower_bound or b.upper_bound < a.lower_bound)


def rank_windows(windows: list[CalendarWindow]) -> list[CalendarWindow]:
    """Sort by ascending estimate (ties: smaller days_left) and stamp rank, label and deltas."""
    ordered = sorted(windows, key=lambda window: (window.estimated_fare, window.days_left))
    total = len(ordered)
    lowest = ordered[0] if ordered else None
    for position, window in enumerate(ordered, start=1):
        window.rank = position
        if total == 1:
            window.label = "only"
        elif position == 1:
            window.label = "lowest"
        elif position == total:
            window.label = "highest"
        else:
            window.label = "typical"
        window.is_lowest = position == 1
        window.is_highest = position == total and total > 1
        if lowest is not None:
            delta = round(window.estimated_fare - lowest.estimated_fare, 2)
            window.difference_from_lowest_inr = delta
            window.difference_from_lowest_pct = (
                round(100 * delta / lowest.estimated_fare, 2)
                if lowest.estimated_fare > 0
                else None
            )
            # The lowest window is not compared with itself; every other window is.
            window.overlaps_lowest_interval = (
                False if window.is_lowest else intervals_overlap(window, lowest)
            )
    return ordered


def _comparison_note(windows: list[CalendarWindow], meaningful: bool) -> str:
    lowest = windows[0]
    if len(windows) == 1:
        return (
            f"Only one booking window was compared ({lowest.days_left} days before departure), so no "
            "comparison between windows is possible."
        )
    if meaningful:
        return (
            f"The lowest model estimate is at {lowest.days_left} days before departure, "
            f"{lowest.difference_from_lowest_pct or 0.0:.1f} % below the highest window compared, and "
            "no other window's interval overlaps its interval. This is a comparison of model "
            "estimates, not a guarantee that this window is the cheapest."
        )
    overlapping = [
        window.days_left for window in windows if window.overlaps_lowest_interval
    ]
    if overlapping:
        listed = ", ".join(str(day) for day in overlapping)
        return (
            f"The lowest estimate is at {lowest.days_left} days before departure, but the interval of "
            f"{listed} day(s) before departure overlaps its interval, so the ranking between them is "
            "inside the model's own error and no window can be called better."
        )
    return (
        f"The lowest estimate is at {lowest.days_left} days before departure and its interval does not "
        f"overlap another window's, but the total span is under {MEANINGFUL_SPAN_PCT:.0f} % of the "
        "lowest estimate — too small, against this model's error, to treat as a real difference."
    )


def summarise(windows: list[CalendarWindow]) -> CalendarSummary:
    """Lowest/highest, span and whether the ranking survives the model's own error bands."""
    if not windows:
        return CalendarSummary(
            lowest=None,
            highest=None,
            windows_compared=0,
            span_inr=None,
            span_pct=None,
            meaningful_difference=False,
            indistinguishable_from_lowest=[],
            ranking_method=RANKING_METHOD,
            comparison_note="No booking window was compared.",
        )

    lowest = windows[0]
    highest = windows[-1]
    span = round(highest.estimated_fare - lowest.estimated_fare, 2)
    span_pct = (
        round(100 * span / lowest.estimated_fare, 2) if lowest.estimated_fare > 0 else None
    )
    overlapping = [window.days_left for window in windows if window.overlaps_lowest_interval]
    bands_present = all(
        window.lower_bound is not None and window.upper_bound is not None for window in windows
    )
    meaningful = bool(
        len(windows) > 1
        and bands_present
        and not overlapping
        and span_pct is not None
        and span_pct >= MEANINGFUL_SPAN_PCT
    )
    return CalendarSummary(
        lowest=lowest,
        highest=highest if len(windows) > 1 else None,
        windows_compared=len(windows),
        span_inr=span,
        span_pct=span_pct,
        meaningful_difference=meaningful,
        indistinguishable_from_lowest=overlapping,
        ranking_method=RANKING_METHOD,
        comparison_note=_comparison_note(windows, meaningful),
    )


# ----------------------------------------------------------------------------- the service
class FareCalendarService:
    """Builds one calendar from one itinerary.

    Stateless on purpose (Phase 11 design): a request is a read-only projection of the served model,
    and storing 31 estimate rows per request would add a table nobody reads. Phase 9's
    `fare_scenarios.origin_kind` already accepts `'calendar'` if a later phase wants persistence.
    """

    def __init__(self, settings: Settings, model: ModelService):
        self.settings = settings
        self.model = model

    def _model_ref(self) -> ModelRef:
        meta = self.model.ensure_ready().metadata
        return ModelRef(
            name=meta.get("display_name", "Random Forest"),
            version=meta.get("model_version", "unknown"),
            family=meta.get("family", "bagging"),
            algorithm=meta.get("selected_model_key") or meta.get("algorithm_detail"),
        )

    def _window(self, days_left: int, result: dict[str, Any]) -> CalendarWindow:
        lower = result.get("interval_lower")
        upper = result.get("interval_upper")
        estimate = float(result["predicted_fare"])
        band = (
            (estimate, float(lower), float(upper))
            if lower is not None and upper is not None
            else None
        )
        return CalendarWindow(
            days_left=days_left,
            # Values are passed through unrounded so the row equals /predict exactly.
            estimated_fare=estimate,
            lower_bound=None if lower is None else float(lower),
            upper_bound=None if upper is None else float(upper),
            interval_nominal_coverage=result.get("interval_nominal_coverage"),
            interval_empirical_coverage_pct=result.get("interval_empirical_coverage"),
            confidence=confidence_for(band),  # type: ignore[arg-type]
            rank=0,
            label="only",
        )

    @staticmethod
    def _estimate(window: CalendarWindow) -> FareEstimate:
        """The lowest window in the shared shape clients already render."""
        return FareEstimate(
            estimated_fare=window.estimated_fare,
            lower_bound=window.lower_bound,
            upper_bound=window.upper_bound,
            interval_nominal_coverage=window.interval_nominal_coverage,
            interval_empirical_coverage_pct=window.interval_empirical_coverage_pct,
            interval_note=(
                "Bounds describe model error on the training corpus, not a guaranteed fare range "
                "and not a live quotation."
            ),
        )

    def build(self, payload: FareCalendarRequest, request_id: str) -> FareCalendarResponse:
        started = time.perf_counter()
        days = list(payload.days_left) if payload.days_left else list(DEFAULT_WINDOWS)
        base = payload.itinerary_payload()

        results: list[tuple[int, dict[str, Any]]] = []
        for day in days:
            # The only prediction entry point, exactly as /predict calls it.
            result = self.model.predict({**base, "days_left": day})
            results.append((day, result))

        windows = rank_windows([self._window(day, result) for day, result in results])
        summary = summarise(windows)
        model_ref = self._model_ref()
        now = datetime.now(UTC)
        label = summary.lowest
        provenance_confidence: Literal["low", "medium", "high", "unknown"] = (
            label.confidence if label is not None else "unknown"
        )

        latency_ms = (time.perf_counter() - started) * 1000
        log.info(
            "fare_calendar_ok request_id=%s windows=%d lowest_days=%s lowest_fare=%s "
            "meaningful=%s latency_ms=%.2f",
            request_id,
            len(windows),
            label.days_left if label else None,
            round(label.estimated_fare, 2) if label else None,
            summary.meaningful_difference,
            latency_ms,
        )

        return FareCalendarResponse(
            request_id=request_id,
            generated_at=now,
            itinerary=results[0][1].get("inputs_used", {}) if results else base,
            supported_days_left={
                "min": SUPPORTED_DAYS_LEFT_MIN,
                "max": SUPPORTED_DAYS_LEFT_MAX,
            },
            windows=windows,
            summary=summary,
            comparison_point=self._estimate(label) if label is not None else None,
            model=model_ref,
            methodology=METHODOLOGY,
            limitations=list(LIMITATIONS),
            provenance=CalendarProvenance(
                model_version=model_ref.version,
                confidence=provenance_confidence,
                generated_at=now,
                limitations=list(LIMITATIONS),
            ),
            created_at=now,
        )
