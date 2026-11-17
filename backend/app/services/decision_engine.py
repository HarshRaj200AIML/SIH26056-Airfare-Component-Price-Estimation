"""Buy-now vs wait decision rules — pure functions, no model, no I/O.

Why this module exists separately from the service: the rules are the product's scientific claim, so
they must be readable, deterministic and testable without a database or a trained artefact.

What the engine is allowed to use
---------------------------------
* the point estimate and its split-conformal interval (model error, not a future price);
* the user's quoted fare, if any;
* the user's budget, if any;
* the user's risk preference, which widens or narrows the tolerance band.

What it must never do
---------------------
* predict future fare movement — the corpus has no departure date and no booking timestamp, so no
  forecasting model exists and none is implied;
* emit a probability of a price drop;
* claim that WAIT means the fare will fall. WAIT means "this quote is poor value against the model's
  expectation for this itinerary", nothing more;
* answer BOOK or WAIT when the evidence cannot separate the quote from the model's own error band.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

DECISION_BOOK = "book"
DECISION_WAIT = "wait"
DECISION_INSUFFICIENT = "insufficient_evidence"

#: Interval width (2 x half-width) as a fraction of the estimate above which the band is too wide to
#: justify an action. 1.50 means the band spans 150 % of the point estimate. The corpus's 80 %
#: conformal bands sit near 1.10 (about +/-55 %), so ordinary itineraries stay actionable and are
#: flagged `low` confidence instead; only a band wider than one and a half times the estimate is
#: treated as uninformative.
INTERVAL_WIDTH_LIMIT = 1.50

#: Risk preference scales the tolerance band around the estimate. Below the lower edge is "cheap",
#: above the upper edge is "expensive". A cautious traveller needs a bigger deviation to act; an
#: aggressive one acts on smaller deviations. The model's interval itself is never changed.
RISK_TOLERANCE: dict[str, float] = {"low": 1.15, "medium": 1.0, "high": 0.85}

#: Confidence tiers by relative half-width ((upper - lower) / 2 / estimate).
CONFIDENCE_HIGH_MAX = 0.15
CONFIDENCE_MEDIUM_MAX = 0.30

Position = Literal["below", "inside", "above"]

LIMITATIONS: tuple[str, ...] = (
    "The model estimates a fare from historical patterns; it does not forecast future prices.",
    "Bounds are split-conformal model-error bands (80 % nominal, 81.92 % measured), not a "
    "guaranteed fare range and not a live quotation.",
    "The training corpus has no departure date or booking timestamp, so seasonality, weekday and "
    "holiday effects are not modelled and no future-date accuracy is claimed.",
    "Your quoted fare is taken at face value: the service cannot verify it against an airline or "
    "inventory feed.",
)


@dataclass(frozen=True)
class FareBand:
    """The model's estimate and its error band for one itinerary."""

    estimate: float
    lower: float
    upper: float
    nominal_coverage: float | None = None
    empirical_coverage_pct: float | None = None

    @property
    def half_width(self) -> float:
        return (self.upper - self.lower) / 2.0

    @property
    def relative_width(self) -> float:
        """Band width as a fraction of the estimate (0.4 = +/-20 %)."""
        return (self.upper - self.lower) / self.estimate if self.estimate > 0 else float("inf")

    @property
    def relative_half_width(self) -> float:
        return self.half_width / self.estimate if self.estimate > 0 else float("inf")


@dataclass(frozen=True)
class DecisionInput:
    band: FareBand
    quoted_fare: float | None = None
    max_budget: float | None = None
    risk_preference: str = "medium"


@dataclass(frozen=True)
class DecisionOutcome:
    decision: str
    reason_code: str
    confidence: str
    position: Position | None
    tolerance: float
    effective_lower: float
    effective_upper: float
    potential_savings_low: float | None
    potential_savings_high: float | None
    factors: tuple[str, ...]
    rationale: str
    limitations: tuple[str, ...] = LIMITATIONS


def _band_edges(band: FareBand, tolerance: float) -> tuple[float, float]:
    """Widen (tolerance > 1) or narrow (< 1) the band around the estimate, never past it."""
    lower = band.estimate - (band.estimate - band.lower) * tolerance
    upper = band.estimate + (band.upper - band.estimate) * tolerance
    return round(lower, 2), round(upper, 2)


def _position(quoted: float, lower: float, upper: float) -> Position:
    if quoted < lower:
        return "below"
    if quoted > upper:
        return "above"
    return "inside"


def _confidence(band: FareBand) -> str:
    relative = band.relative_half_width
    if relative <= CONFIDENCE_HIGH_MAX:
        return "high"
    if relative <= CONFIDENCE_MEDIUM_MAX:
        return "medium"
    return "low"


def decide(payload: DecisionInput) -> DecisionOutcome:
    """Apply the documented rules in order; the first matching rule wins.

    Rules (see docs/phase_10/decision_engine_design.md):
      1. no quoted fare                        -> insufficient_evidence / no_quote
      2. band wider than INTERVAL_WIDTH_LIMIT  -> insufficient_evidence / interval_too_wide
      3. quote above budget, estimate above it -> insufficient_evidence / budget_below_estimate
      4. quote above budget (estimate fits)    -> wait / over_budget
      5. quote below the tolerance band        -> book / quote_below_band
      6. quote above the tolerance band        -> wait / quote_above_band
      7. otherwise (inside the band)           -> insufficient_evidence / quote_within_band
    """
    band = payload.band
    risk = payload.risk_preference if payload.risk_preference in RISK_TOLERANCE else "medium"
    tolerance = RISK_TOLERANCE[risk]
    lower, upper = _band_edges(band, tolerance)
    estimate = round(band.estimate, 2)
    width_pct = round(band.relative_width * 100, 2)

    factors: list[str] = [
        f"interval_width_{width_pct}pct_of_estimate",
        f"risk_{risk}_tolerance_{tolerance}",
    ]
    if payload.max_budget is not None:
        budget = round(float(payload.max_budget), 2)
        if budget >= estimate:
            factors.append(f"budget_headroom_{round(budget - estimate, 2)}")
        else:
            factors.append(f"budget_below_estimate_by_{round(estimate - budget, 2)}")

    def outcome(
        *,
        decision: str,
        reason: str,
        confidence: str,
        position: Position | None,
        rationale: str,
        savings: tuple[float, float] | None = None,
    ) -> DecisionOutcome:
        return DecisionOutcome(
            decision=decision,
            reason_code=reason,
            confidence=confidence,
            position=position,
            tolerance=tolerance,
            effective_lower=lower,
            effective_upper=upper,
            potential_savings_low=savings[0] if savings else None,
            potential_savings_high=savings[1] if savings else None,
            factors=tuple(factors),
            rationale=rationale,
        )

    # --- 1. nothing to compare against -------------------------------------------------
    if payload.quoted_fare is None:
        return outcome(
            decision=DECISION_INSUFFICIENT,
            reason="no_quote",
            confidence="unknown",
            position=None,
            rationale=(
                f"No quoted fare was supplied, so the service cannot compare your price with the "
                f"model estimate of {estimate:,.2f} INR. The estimate and its interval are still "
                f"shown; add the fare you were quoted to receive a recommendation."
            ),
        )

    quoted = round(float(payload.quoted_fare), 2)
    position = _position(quoted, lower, upper)
    factors.insert(0, f"quote_{position}_model_band")

    # --- 2. the band cannot separate anything ------------------------------------------
    if band.relative_width > INTERVAL_WIDTH_LIMIT:
        return outcome(
            decision=DECISION_INSUFFICIENT,
            reason="interval_too_wide",
            confidence="low",
            position=position,
            rationale=(
                f"The model's interval spans {width_pct:.0f} % of the estimate "
                f"({band.lower:,.2f}–{band.upper:,.2f} INR), which is too wide to judge whether "
                f"{quoted:,.2f} INR is good value. Treat the estimate as indicative only."
            ),
        )

    # --- 3./4. budget constraints -------------------------------------------------------
    if payload.max_budget is not None:
        budget = round(float(payload.max_budget), 2)
        if quoted > budget:
            if estimate > budget:
                return outcome(
                    decision=DECISION_INSUFFICIENT,
                    reason="budget_below_estimate",
                    confidence="unknown",
                    position=position,
                    rationale=(
                        f"The quote ({quoted:,.2f} INR) and the model estimate "
                        f"({estimate:,.2f} INR) both exceed your budget of {budget:,.2f} INR. No "
                        f"recommendation can satisfy that constraint; consider a different cabin, "
                        f"route or travel window."
                    ),
                )
            return outcome(
                decision=DECISION_WAIT,
                reason="over_budget",
                confidence=_confidence(band),
                position=position,
                rationale=(
                    f"The quote ({quoted:,.2f} INR) is above your budget of {budget:,.2f} INR, "
                    f"while the model estimate ({estimate:,.2f} INR) is within it. At this price "
                    f"the booking does not fit the budget. This is a statement about this quote, "
                    f"not a prediction that fares will fall."
                ),
            )

    # --- 5. cheap against the band -------------------------------------------------------
    if position == "below":
        return outcome(
            decision=DECISION_BOOK,
            reason="quote_below_band",
            confidence=_confidence(band),
            position=position,
            rationale=(
                f"The quoted {quoted:,.2f} INR is below the model's lower bound of "
                f"{band.lower:,.2f} INR for this itinerary, i.e. cheaper than the model expects "
                f"given the airline, cabin, stops and booking window. Booking now is the value "
                f"choice; the model cannot promise the price will not fall further."
            ),
        )

    # --- 6. expensive against the band ---------------------------------------------------
    if position == "above":
        low = round(quoted - band.upper, 2)
        high = round(quoted - estimate, 2)
        return outcome(
            decision=DECISION_WAIT,
            reason="quote_above_band",
            confidence=_confidence(band),
            position=position,
            rationale=(
                f"The quoted {quoted:,.2f} INR is above the model's upper bound of "
                f"{band.upper:,.2f} INR, so it is poor value against the model's expectation of "
                f'{estimate:,.2f} INR. WAIT here means "do not accept this quote yet" — it is '
                f"not a forecast that the fare will fall."
            ),
            savings=(low, high) if high > 0 else None,
        )

    # --- 7. indistinguishable from the model's expectation -------------------------------
    return outcome(
        decision=DECISION_INSUFFICIENT,
        reason="quote_within_band",
        confidence=_confidence(band),
        position=position,
        rationale=(
            f"The quoted {quoted:,.2f} INR lies inside the model's interval "
            f"({band.lower:,.2f}–{band.upper:,.2f} INR), so it cannot be separated from the "
            f"model's own error. Neither booking nor waiting is supported by this evidence."
        ),
    )
