"""Phase 12 — route and budget optimizer.

One served model, one corpus, no invented itineraries.

Candidate generation
--------------------
* **Direct**: every carrier the caller cares about on the requested directional route, priced with
  ``ModelService.predict``. The duration is the caller's value or the median scheduled duration
  observed on that route in the training corpus.
* **Theoretical connecting**: for each hub city, the two legs must both be supported routes. The
  candidate's fare is the sum of the two model estimates and its duration is the sum of the two
  scheduled flight times. No layover, schedule, carrier agreement or through-ticket price exists in
  this dataset, so the candidate is labelled ``theoretical_connecting``, ``bookable = False`` and
  carries a warning.

Ranking
-------
A documented additive score (lower is better):

    fare            0–40   normalised position between the cheapest and dearest candidate
    uncertainty     0–25   relative conformal half-width of that candidate
    budget          0/25/50  over budget costs 25, plus up to 25 more for the size of the overshoot
    airline        −8      preferred carrier listed by the caller
    duration        +100    exceeds ``max_duration_hours`` (ranked last, never hidden)

Every term is returned in ``ranking_components`` so a user can disagree with the ranking on the
numbers rather than on a black box.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from backend.app.core.config import Settings
from backend.app.core.logging import get_logger
from backend.app.schemas.response import FareEstimate, ModelRef
from backend.app.schemas.route_optimizer import (
    AlternativesResponse,
    RankingComponent,
    RouteCandidate,
    RouteOptimizeRequest,
    RouteOptimizeResponse,
)
from backend.app.services.model_service import ModelService
from backend.app.services.reference_data import corpus

log = get_logger("routes")

FARE_WEIGHT = 40.0
UNCERTAINTY_WEIGHT = 25.0
BUDGET_OVER_PENALTY = 25.0
BUDGET_OVERSHOOT_MAX = 25.0
PREFERENCE_BONUS = -8.0
DURATION_PENALTY = 100.0

RANKING_METHOD = (
    "additive score: normalised fare (0–40) + relative interval width (0–25) + budget penalty "
    "(over budget 25, up to 25 more for the overshoot) + preferred-airline bonus (−8) + duration "
    "penalty (+100 when the constraint is exceeded). Lower is better; ties break on lower fare then "
    "candidate id."
)

LIMITATIONS: tuple[str, ...] = (
    "Every fare here is a model estimate from historical patterns, not a live or bookable price.",
    "A connecting candidate is two independent estimates added together. No layover, schedule, "
    "carrier agreement or through-ticket fare exists in this dataset, so a connection is never "
    "claimed to be a real itinerary and its duration excludes the layover.",
    "Durations are median scheduled flight times from the training corpus, not a timetable. No "
    "departure time, date or season is modelled.",
    "Prediction intervals are split-conformal model-error bands (80 % nominal), not a guaranteed "
    "fare range.",
    "Hyderabad–Bangalore Business and the Business cabin overall carry materially higher error; see "
    "GET /api/v1/model-info.",
    "No multicity, surface-transport or alternative-airport option is produced: those would require "
    "data this project does not have.",
)


# --------------------------------------------------------------------------- pure helpers
def _normalise(value: float, low: float, high: float) -> float:
    if high <= low:
        return 0.0
    return (value - low) / (high - low)


def budget_status(candidate: RouteCandidate, budget: float | None) -> tuple[str, float | None]:
    if budget is None:
        return "unknown", None
    headroom = round(budget - candidate.estimated_fare, 2)
    return ("within" if headroom >= 0 else "over"), headroom


def rank_candidates(
    candidates: list[RouteCandidate], budget: float | None, preferred: list[str]
) -> list[RouteCandidate]:
    """Score, sort and annotate. Pure: no model, database or clock is touched."""
    if not candidates:
        return []

    fares = [item.estimated_fare for item in candidates]
    low, high = min(fares), max(fares)

    for item in candidates:
        components: list[RankingComponent] = []

        fare_term = FARE_WEIGHT * _normalise(item.estimated_fare, low, high)
        components.append(
            RankingComponent(
                name="fare",
                value=round(fare_term, 3),
                note=f"{FARE_WEIGHT:.0f} × normalised position between ₹{low:,.0f} and ₹{high:,.0f}",
            )
        )

        relative = item.relative_half_width_pct
        uncertainty_term = UNCERTAINTY_WEIGHT * min((relative or 0.0) / 100.0, 1.0)
        components.append(
            RankingComponent(
                name="uncertainty",
                value=round(uncertainty_term, 3),
                note=(
                    f"relative interval half-width {relative:.1f} %"
                    if relative is not None
                    else "interval unavailable"
                ),
            )
        )

        status, headroom = budget_status(item, budget)
        item.budget_status = status  # type: ignore[assignment]
        item.headroom_inr = headroom
        budget_term = 0.0
        if status == "over" and budget and budget > 0:
            overshoot = (item.estimated_fare - budget) / budget
            budget_term = BUDGET_OVER_PENALTY + BUDGET_OVERSHOOT_MAX * min(max(overshoot, 0), 1)
        components.append(
            RankingComponent(
                name="budget",
                value=round(budget_term, 3),
                note=(
                    "no budget supplied"
                    if budget is None
                    else f"₹{item.estimated_fare - budget:+,.0f} against a ₹{budget:,.0f} budget"
                ),
            )
        )

        preferred_match = item.airline in preferred
        item.preferred_airline = preferred_match
        components.append(
            RankingComponent(
                name="airline_preference",
                value=PREFERENCE_BONUS if preferred_match else 0.0,
                note="preferred carrier" if preferred_match else "not in the caller's list",
            )
        )

        duration_term = 0.0
        if item.within_duration_limit is False:
            duration_term = DURATION_PENALTY
        components.append(
            RankingComponent(
                name="duration_constraint",
                value=duration_term,
                note=(
                    "no duration supplied"
                    if item.duration_hours is None
                    else f"{item.duration_hours:.2f} h"
                    + (" (exceeds the limit)" if item.within_duration_limit is False else "")
                ),
            )
        )

        item.ranking_components = components
        item.score = round(sum(component.value for component in components), 3)

    candidates.sort(key=lambda item: (item.score, item.estimated_fare, item.candidate_id))
    for position, item in enumerate(candidates, start=1):
        item.rank = position
    return candidates


def explain(candidate: RouteCandidate, best: RouteCandidate | None) -> list[str]:
    """Human-readable reasons, derived from the numbers already computed."""
    lines: list[str] = []
    if candidate.budget_status == "within":
        lines.append(f"Fits the budget with {candidate.headroom_inr:,.0f} INR to spare.")
    elif candidate.budget_status == "over":
        lines.append(
            f"Over budget by {abs(candidate.headroom_inr or 0):,.0f} INR."
        )
    else:
        lines.append("No budget was supplied, so budget fit is not scored.")

    if candidate.kind == "direct":
        lines.append(
            "Direct supported route: one model estimate for this directional pair."
        )
    else:
        lines.append(
            "Two separate model estimates added together; the layover is not modelled and this is "
            "not a through ticket."
        )

    if candidate.relative_half_width_pct is not None:
        lines.append(
            f"Model uncertainty is {candidate.relative_half_width_pct:.1f} % of the estimate "
            f"({candidate.lower_bound:,.0f}–{candidate.upper_bound:,.0f} INR)."
        )
    if candidate.preferred_airline:
        lines.append("Matches one of your preferred carriers.")
    if candidate.within_duration_limit is False:
        lines.append("Exceeds your maximum duration, so it is ranked last.")
    if best is not None and candidate.rank == 1:
        lines.append("Lowest ranking score of the candidates compared here.")
    elif best is not None and candidate.rank > 1:
        delta = candidate.estimated_fare - best.estimated_fare
        lines.append(
            f"Ranks #{candidate.rank}; {delta:+,.0f} INR against the top candidate."
        )
    return lines


# --------------------------------------------------------------------------- the service
class RouteOptimizerService:
    def __init__(self, settings: Settings, model: ModelService, database: Any = None):
        self.settings = settings
        self.model = model
        self.database = database

    # ------------------------------------------------------------------ helpers
    def _model_ref(self) -> ModelRef:
        meta = self.model.ensure_ready().metadata
        return ModelRef(
            name=meta.get("display_name", "Random Forest"),
            version=meta.get("model_version", "unknown"),
            family=meta.get("family", "bagging"),
            algorithm=meta.get("selected_model_key") or meta.get("algorithm_detail"),
        )

    def _catalog(self) -> dict[str, Any]:
        return self.model.catalog()

    def _route_set(self) -> set[tuple[str, str]]:
        return {
            (route["source_city"], route["destination_city"])
            for route in self._catalog()["routes"]
        }

    def _duration(self, source: str, destination: str) -> tuple[float | None, str]:
        data = corpus(self.settings)
        if data is None:
            return None, "unknown"
        value = data.route_duration(source, destination)
        if value is None:
            return None, "unknown"
        return value, "corpus_median"

    def _estimate(
        self, airline: str, source: str, destination: str, duration: float, cabin: str, days: int
    ) -> dict[str, Any]:
        return self.model.predict(
            {
                "airline": airline,
                "source_city": source,
                "destination_city": destination,
                "duration": duration,
                "stops": "zero",
                "days_left": days,
                "cabin": cabin,
            }
        )

    def _candidate(
        self,
        *,
        kind: str,
        airline: str,
        source: str,
        destination: str,
        duration: float | None,
        duration_source: str,
        fare: float,
        lower: float | None,
        upper: float | None,
        via: str | None = None,
        legs: list[str] | None = None,
        warnings: list[str] | None = None,
    ) -> RouteCandidate:
        width = round(upper - lower, 2) if lower is not None and upper is not None else None
        relative = (
            round(100 * (width / 2) / fare, 2) if width is not None and fare > 0 else None
        )
        return RouteCandidate(
            candidate_id=uuid4().hex[:12],
            kind=kind,  # type: ignore[arg-type]
            airline=airline,
            source_city=source,
            destination_city=destination,
            via_city=via,
            legs=legs or [f"{source}→{destination}"],
            stops=0 if kind == "direct" else 1,
            duration_hours=duration,
            duration_source=duration_source,  # type: ignore[arg-type]
            duration_excludes_layover=kind != "direct",
            estimated_fare=round(fare, 2),
            lower_bound=None if lower is None else round(lower, 2),
            upper_bound=None if upper is None else round(upper, 2),
            interval_width_inr=width,
            relative_half_width_pct=relative,
            warnings=warnings or [],
            bookable=False,
            data_quality="verified_metadata" if kind == "direct" else "estimated",
        )

    # ------------------------------------------------------------------- build
    def optimize(
        self, payload: RouteOptimizeRequest, request_id: str
    ) -> RouteOptimizeResponse:
        started = time.perf_counter()
        catalog = self._catalog()
        known_cities = [city.lower() for city in catalog["cities"]]
        known_airlines = list(catalog["airlines"])
        routes = self._route_set()

        source = payload.source_city
        destination = payload.destination_city
        unknown = [
            city
            for city in (source, destination)
            if city.lower() not in known_cities
        ]
        if unknown:
            # Pydantic cannot know the model's category list; the API answers honestly instead of
            # predicting on a city the model never saw.
            return self._unsupported(
                payload,
                request_id,
                f"Unknown city in the model's catalog: {', '.join(unknown)}. Supported cities: "
                f"{', '.join(catalog['cities'])}.",
            )

        preferred = [name for name in (payload.airlines or []) if name in known_airlines]
        ignored = [name for name in (payload.airlines or []) if name not in known_airlines]
        if payload.airlines and not preferred:
            return self._unsupported(
                payload,
                request_id,
                "None of the requested airlines is in the model's catalog: "
                f"{', '.join(catalog['airlines'])}.",
            )

        direct_supported = (source, destination) in routes
        direct_duration = payload.duration
        duration_source = "request"
        if direct_duration is None:
            direct_duration, duration_source = self._duration(source, destination)

        candidates: list[RouteCandidate] = []
        notes: list[str] = []
        if ignored:
            notes.append(
                "Ignored airlines that are not in the catalog: " + ", ".join(ignored)
            )

        airlines = preferred or known_airlines
        direct_estimate: FareEstimate | None = None

        if direct_supported and direct_duration is not None:
            for airline in airlines:
                result = self._estimate(
                    airline, source, destination, direct_duration, payload.cabin, payload.days_left
                )
                candidate = self._candidate(
                    kind="direct",
                    airline=airline,
                    source=source,
                    destination=destination,
                    duration=direct_duration,
                    duration_source=duration_source,
                    fare=float(result["predicted_fare"]),
                    lower=result.get("interval_lower"),
                    upper=result.get("interval_upper"),
                )
                candidates.append(candidate)
            if candidates:
                primary = candidates[0]
                direct_estimate = FareEstimate(
                    estimated_fare=primary.estimated_fare,
                    lower_bound=primary.lower_bound,
                    upper_bound=primary.upper_bound,
                    interval_nominal_coverage=0.8,
                    interval_note=(
                        "Bounds describe model error on the training corpus, not a guaranteed fare "
                        "range and not a live quotation."
                    ),
                )

        # Theoretical two-leg candidates through every other supported city.
        if len(catalog["cities"]) > 2:
            hubs = [
                city
                for city in catalog["cities"]
                if city.lower() not in {source.lower(), destination.lower()}
            ]
            for hub in hubs:
                if (source, hub) not in routes or (hub, destination) not in routes:
                    continue
                leg_a, _ = self._duration(source, hub)
                leg_b, _ = self._duration(hub, destination)
                if leg_a is None or leg_b is None:
                    continue
                for airline in airlines:
                    first = self._estimate(
                        airline, source, hub, leg_a, payload.cabin, payload.days_left
                    )
                    second = self._estimate(
                        airline, hub, destination, leg_b, payload.cabin, payload.days_left
                    )
                    fare = float(first["predicted_fare"]) + float(second["predicted_fare"])
                    lower = (
                        float(first["interval_lower"]) + float(second["interval_lower"])
                        if first.get("interval_lower") is not None
                        and second.get("interval_lower") is not None
                        else None
                    )
                    upper = (
                        float(first["interval_upper"]) + float(second["interval_upper"])
                        if first.get("interval_upper") is not None
                        and second.get("interval_upper") is not None
                        else None
                    )
                    candidates.append(
                        self._candidate(
                            kind="theoretical_connecting",
                            airline=airline,
                            source=source,
                            destination=destination,
                            duration=round(leg_a + leg_b, 2),
                            duration_source="sum_of_legs",
                            fare=fare,
                            lower=lower,
                            upper=upper,
                            via=hub,
                            legs=[f"{source}→{hub}", f"{hub}→{destination}"],
                            warnings=[
                                "Not bookable: this is two separate model estimates, not a "
                                "connecting itinerary.",
                                "Duration sums the two scheduled flight times and excludes any "
                                "layover and minimum connection time.",
                                "The interval is the sum of two independent conformal bands, so it "
                                "is not a calibrated interval for a through ticket.",
                            ],
                        )
                    )

        if payload.max_duration_hours is not None:
            for candidate in candidates:
                if candidate.duration_hours is None:
                    candidate.within_duration_limit = None
                else:
                    candidate.within_duration_limit = (
                        candidate.duration_hours <= payload.max_duration_hours
                    )

        if not candidates:
            reason = (
                f"The route {source}→{destination} is not in the trained corpus"
                if not direct_supported
                else f"No duration is available for {source}→{destination}, so the model cannot be "
                "called for it."
            )
            reason += (
                " and no two supported legs share a hub for it. No candidate is fabricated."
            )
            return self._unsupported(payload, request_id, reason)

        ranked = rank_candidates(candidates, payload.budget, preferred)
        best = ranked[0]
        for candidate in ranked:
            candidate.explanation = explain(candidate, best)

        if payload.budget is not None:
            feasible = any(item.estimated_fare <= payload.budget for item in ranked)
            feasibility = "feasible" if feasible else "infeasible"
        else:
            feasibility = "insufficient_evidence"

        if feasibility == "infeasible":
            recommendation = (
                f"No candidate fits ₹{payload.budget:,.0f}. The cheapest estimate here is "
                f"₹{min(item.estimated_fare for item in ranked):,.0f} "
                f"({best.airline} via {best.via_city or 'direct'}), which is "
                f"₹{min(item.estimated_fare for item in ranked) - payload.budget:,.0f} over budget. "
                "Raising the budget or comparing another booking window is the honest next step."
            )
        else:
            via = f" via {best.via_city}" if best.via_city else " direct"
            recommendation = (
                f"Best ranked option: {best.airline}{via} at about ₹{best.estimated_fare:,.0f} "
                f"(interval ₹{best.lower_bound:,.0f}–₹{best.upper_bound:,.0f}). "
                "A model estimate, not a bookable fare."
            )

        persisted = self._persist(request_id, payload, ranked, feasibility)
        latency_ms = (time.perf_counter() - started) * 1000
        log.info(
            "route_optimize_ok request_id=%s candidates=%d direct_supported=%s feasibility=%s "
            "latency_ms=%.2f",
            request_id,
            len(ranked),
            direct_supported,
            feasibility,
            latency_ms,
        )

        return RouteOptimizeResponse(
            request_id=request_id,
            generated_at=datetime.now(UTC),
            source_city=source,
            destination_city=destination,
            cabin=payload.cabin,
            days_left=payload.days_left,
            supported=True,
            unsupported_reason=" ".join(notes) if notes else None,
            direct_supported=direct_supported,
            direct_estimate=direct_estimate,
            budget=payload.budget,
            feasibility=feasibility,  # type: ignore[arg-type]
            candidates=ranked,
            recommended_candidate_id=best.candidate_id,
            recommendation=recommendation,
            ranking_method=RANKING_METHOD,
            limitations=list(LIMITATIONS),
            model=self._model_ref(),
            persisted=persisted,
            persistence_note=None if persisted else "The plan was served but not stored.",
            created_at=datetime.now(UTC),
        )

    def alternatives(
        self,
        *,
        source_city: str,
        destination_city: str,
        cabin: str,
        days_left: int,
        airlines: list[str] | None,
        request_id: str,
    ) -> AlternativesResponse:
        """Same candidates, no budget scoring and no persistence (a read-only comparison)."""
        payload = RouteOptimizeRequest(
            source_city=source_city,
            destination_city=destination_city,
            cabin=cabin,
            days_left=days_left,
            airlines=airlines,
        )
        full = self.optimize(payload, request_id)
        for candidate in full.candidates:
            candidate.budget_status = "unknown"
            candidate.headroom_inr = None
        return AlternativesResponse(
            request_id=request_id,
            generated_at=datetime.now(UTC),
            source_city=full.source_city,
            destination_city=full.destination_city,
            cabin=full.cabin,
            days_left=full.days_left,
            supported=full.supported,
            unsupported_reason=full.unsupported_reason,
            candidates=full.candidates,
            ranking_method=RANKING_METHOD,
            limitations=list(LIMITATIONS),
            created_at=datetime.now(UTC),
        )

    # ------------------------------------------------------------------ helpers
    def _unsupported(
        self, payload: RouteOptimizeRequest, request_id: str, reason: str
    ) -> RouteOptimizeResponse:
        log.info("route_optimize_unsupported request_id=%s", request_id)
        return RouteOptimizeResponse(
            request_id=request_id,
            generated_at=datetime.now(UTC),
            source_city=payload.source_city,
            destination_city=payload.destination_city,
            cabin=payload.cabin,
            days_left=payload.days_left,
            supported=False,
            unsupported_reason=reason,
            direct_supported=False,
            direct_estimate=None,
            budget=payload.budget,
            feasibility="insufficient_evidence",
            candidates=[],
            recommended_candidate_id=None,
            recommendation=(
                "No estimate is produced: the request is outside the model's verified coverage and "
                "this service does not extrapolate."
            ),
            ranking_method=RANKING_METHOD,
            limitations=list(LIMITATIONS),
            model=None,
            persisted=False,
            created_at=datetime.now(UTC),
        )

    def _persist(
        self,
        request_id: str,
        payload: RouteOptimizeRequest,
        ranked: list[RouteCandidate],
        feasibility: str,
    ) -> bool:
        if self.database is None or not self.settings.persistence_enabled:
            return False
        try:
            from backend.app.database.intelligence_repository import RouteRepository

            with self.database.session() as session:
                RouteRepository(session).record(
                    request_id=request_id,
                    payload=payload,
                    candidates=ranked,
                    feasibility=feasibility,
                )
            return True
        except Exception as exc:
            log.warning(
                "route_persist_failed request_id=%s error=%s", request_id, type(exc).__name__
            )
            return False
