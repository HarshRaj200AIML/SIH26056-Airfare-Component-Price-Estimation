"""Phase 15 — estimated aviation emissions.

Methodology (version ``eco-2024-v1``)
------------------------------------
Distance
    Great-circle distance between the two city reference points, multiplied by a documented routing
    uplift of **1.08** (aircraft do not fly straight lines: procedures, airway routing and terminal
    manoeuvring). A single value is used for every route; no aircraft type, engine or airline is
    assumed, because this project has no such data.

Factors
    UK DESNZ/DEFRA greenhouse-gas conversion factors for **business travel by air**, short-haul,
    **per passenger-kilometre**:

    * CO2, economy: **0.15101 kg CO2 / pkm**
    * CO2e (radiative forcing included), economy: **0.24587 kg CO2e / pkm**

    Long-haul factors are not used: every supported city pair in this corpus is domestic Indian.

Cabin allocation
    Class multipliers of **1.0 (Economy)** and **2.9 (Business)** — a documented seating-area
    allocation, not a measurement. It reflects that a premium seat occupies more of the cabin.

Multi-leg
    ``stops`` adds **7 % per additional stop** for the extra take-off/climb/descent cycle. This is a
    *project assumption*, labelled as such, not part of the factor source.

What this is not
----------------
Not a measured emission, not a per-flight value, not aircraft-specific, and not a certified
calculation (ICAO CORSIA or an airline's own report). It is a planning-grade approximation with a
disclosed method, and it says so in every response.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from backend.app.core.config import Settings
from backend.app.core.logging import get_logger
from backend.app.schemas.eco import (
    EcoAssumption,
    EcoCompareRequest,
    EcoCompareResponse,
    EcoComparisonRow,
    EcoEstimateRequest,
    EcoEstimateResponse,
    EcoMethodologyResponse,
)
from backend.app.services.model_service import ModelService

log = get_logger("eco")

METHODOLOGY_VERSION = "eco-2024-v1"
FACTOR_SOURCE = "UK DESNZ/DEFRA GHG conversion factors — business travel, air, short-haul"
FACTOR_VERSION = "2024"
CO2_FACTOR_KG_PER_PKM = 0.15101
CO2E_FACTOR_KG_PER_PKM = 0.24587
DISTANCE_UPLIFT = 1.08
PER_STOP_UPLIFT = 0.07
CABIN_MULTIPLIERS: dict[str, float] = {"Economy": 1.0, "Business": 2.9}

#: City-centre reference points used for the great-circle distance. Published coordinates, not
#: airport runway positions — another reason the result is labelled approximate.
CITY_POINTS: dict[str, dict[str, float]] = {
    "Delhi": {"lat": 28.6139, "lon": 77.2090},
    "Mumbai": {"lat": 19.0760, "lon": 72.8777},
    "Bangalore": {"lat": 12.9716, "lon": 77.5946},
    "Chennai": {"lat": 13.0827, "lon": 80.2707},
    "Kolkata": {"lat": 22.5726, "lon": 88.3639},
    "Hyderabad": {"lat": 17.3850, "lon": 78.4867},
}

EARTH_RADIUS_KM = 6371.0088

ASSUMPTIONS: tuple[EcoAssumption, ...] = (
    EcoAssumption(
        topic="Distance",
        statement=(
            "Great-circle distance between city reference points, multiplied by a 1.08 routing "
            "uplift; no airport-to-airport taxi distance, holding pattern or diversion is modelled."
        ),
    ),
    EcoAssumption(
        topic="Aircraft",
        statement=(
            "No aircraft type, engine, age or load factor is assumed. The factor is an average for "
            "short-haul economy travel, applied uniformly to every route."
        ),
    ),
    EcoAssumption(
        topic="Cabin",
        statement=(
            "Economy 1.0 ×, Business 2.9 × the economy factor: a seating-area allocation from the "
            "same factor set, not a measurement of this cabin on this aircraft."
        ),
    ),
    EcoAssumption(
        topic="Occupancy",
        statement=(
            "The factor already includes an average passenger load. This service does not model the "
            "load factor of the specific flight."
        ),
    ),
    EcoAssumption(
        topic="Multi-leg",
        statement=(
            "Each additional stop adds 7 % for the extra take-off and climb cycle. This is a project "
            "assumption, not a value from the factor source."
        ),
    ),
)

LIMITATIONS: tuple[str, ...] = (
    "This is an estimate of CO2 and CO2e from a route-level approximation, not a measured emission "
    "and not an airline's reported figure.",
    "CO2 (climate impact of carbon dioxide alone) and CO2e (including radiative forcing) are "
    "reported separately. The CO2e figure is the larger of the two and is not a CO2 measurement.",
    "Only the two cabins in the model's catalog are supported; premium-economy and first-class "
    "multipliers are not implemented.",
    "Nothing here covers non-CO2 effects beyond the radiative-forcing factor, contrails, SAF "
    "blending, or airport ground emissions.",
    "The result is not comparable with a certified calculator (ICAO CORSIA, an airline report) and "
    "should not be used for offsetting claims, regulatory reporting or advertising.",
)


def haversine_km(a: dict[str, float], b: dict[str, float]) -> float:
    lat1, lon1 = math.radians(a["lat"]), math.radians(a["lon"])
    lat2, lon2 = math.radians(b["lat"]), math.radians(b["lon"])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def route_distance_km(source: str, destination: str) -> float | None:
    """Great-circle × routing uplift, or ``None`` for a city this project has no reference point for."""
    start = CITY_POINTS.get(source)
    end = CITY_POINTS.get(destination)
    if start is None or end is None:
        return None
    return round(haversine_km(start, end) * DISTANCE_UPLIFT, 1)


def compute(
    *, source: str, destination: str, cabin: str, passengers: int, stops: int
) -> dict[str, Any] | None:
    """Pure emission arithmetic. ``None`` when the route cannot be placed on the map."""
    distance = route_distance_km(source, destination)
    if distance is None or distance <= 0:
        return None
    multiplier = CABIN_MULTIPLIERS.get(cabin, 1.0)
    stop_uplift = 1 + PER_STOP_UPLIFT * max(stops, 0)
    co2_per_passenger = distance * CO2_FACTOR_KG_PER_PKM * multiplier * stop_uplift
    co2e_per_passenger = distance * CO2E_FACTOR_KG_PER_PKM * multiplier * stop_uplift
    return {
        "distance_km": distance,
        "cabin_multiplier": multiplier,
        "stops": stops,
        "co2_kg_per_passenger": round(co2_per_passenger, 2),
        "co2e_kg_per_passenger": round(co2e_per_passenger, 2),
        "co2_kg_total": round(co2_per_passenger * passengers, 2),
        "co2e_kg_total": round(co2e_per_passenger * passengers, 2),
        "grams_co2e_per_passenger_km": round(
            co2e_per_passenger * 1000 / distance if distance else 0.0, 2
        ),
    }


class EcoService:
    def __init__(self, settings: Settings, model: ModelService, database: Any = None):
        self.settings = settings
        self.model = model
        self.database = database

    def _known_cities(self) -> list[str]:
        try:
            return list(self.model.catalog()["cities"])
        except Exception:  # a degraded model must not block a pure-arithmetic feature
            return list(CITY_POINTS)

    def estimate(self, payload: EcoEstimateRequest, request_id: str) -> EcoEstimateResponse:
        known = self._known_cities()
        for city in (payload.source_city, payload.destination_city):
            if city not in known:
                raise ValueError(f"unsupported city {city!r}; supported: {', '.join(known)}")

        computed = compute(
            source=payload.source_city,
            destination=payload.destination_city,
            cabin=payload.cabin,
            passengers=payload.passengers,
            stops=payload.stops,
        )
        if computed is None:
            raise ValueError(
                "No reference coordinates exist for this city pair, so no distance and no emission "
                "estimate can be produced."
            )

        persisted = self._persist(request_id, payload, computed)
        log.info(
            "eco_estimate request_id=%s route=%s-%s distance_km=%.1f co2e_kg=%.2f",
            request_id,
            payload.source_city,
            payload.destination_city,
            computed["distance_km"],
            computed["co2e_kg_per_passenger"],
        )
        now = datetime.now(UTC)
        return EcoEstimateResponse(
            request_id=request_id,
            generated_at=now,
            source_city=payload.source_city,
            destination_city=payload.destination_city,
            cabin=payload.cabin,
            passengers=payload.passengers,
            stops=payload.stops,
            distance_km=computed["distance_km"],
            distance_method=(
                "great-circle between city reference points × 1.08 routing uplift"
            ),
            distance_uplift_factor=DISTANCE_UPLIFT,
            co2_kg_per_passenger=computed["co2_kg_per_passenger"],
            co2e_kg_per_passenger=computed["co2e_kg_per_passenger"],
            co2_kg_total=computed["co2_kg_total"],
            co2e_kg_total=computed["co2e_kg_total"],
            grams_co2e_per_passenger_km=computed["grams_co2e_per_passenger_km"],
            cabin_multiplier=computed["cabin_multiplier"],
            co2_factor_kg_per_pkm=CO2_FACTOR_KG_PER_PKM,
            co2e_factor_kg_per_pkm=CO2E_FACTOR_KG_PER_PKM,
            factor_source=FACTOR_SOURCE,
            factor_version=FACTOR_VERSION,
            methodology_version=METHODOLOGY_VERSION,
            assumptions=list(ASSUMPTIONS),
            limitations=list(LIMITATIONS),
            persisted=persisted,
            created_at=now,
        )

    def compare(self, payload: EcoCompareRequest, request_id: str) -> EcoCompareResponse:
        rows: list[EcoComparisonRow] = []
        for route in payload.routes:
            computed = compute(
                source=route.source_city,
                destination=route.destination_city,
                cabin=payload.cabin,
                passengers=payload.passengers,
                stops=route.stops,
            )
            if computed is None:
                continue
            rows.append(
                EcoComparisonRow(
                    source_city=route.source_city,
                    destination_city=route.destination_city,
                    cabin=payload.cabin,
                    distance_km=computed["distance_km"],
                    co2e_kg_per_passenger=computed["co2e_kg_per_passenger"],
                    co2_kg_per_passenger=computed["co2_kg_per_passenger"],
                    rank=0,
                    difference_vs_lowest_kg=0.0,
                    difference_vs_lowest_pct=None,
                )
            )
        if not rows:
            raise ValueError("No route in the request has reference coordinates.")

        rows.sort(key=lambda row: (row.co2e_kg_per_passenger, row.distance_km))
        lowest = rows[0]
        for position, row in enumerate(rows, start=1):
            row.rank = position
            row.difference_vs_lowest_kg = round(
                row.co2e_kg_per_passenger - lowest.co2e_kg_per_passenger, 2
            )
            row.difference_vs_lowest_pct = (
                round(100 * row.difference_vs_lowest_kg / lowest.co2e_kg_per_passenger, 1)
                if lowest.co2e_kg_per_passenger > 0
                else None
            )

        now = datetime.now(UTC)
        return EcoCompareResponse(
            request_id=request_id,
            generated_at=now,
            cabin=payload.cabin,
            passengers=payload.passengers,
            rows=rows,
            lowest=lowest,
            lowest_note=(
                f"Lowest estimated emissions: {lowest.source_city}→{lowest.destination_city} at "
                f"{lowest.co2e_kg_per_passenger:,.2f} kg CO2e per passenger over "
                f"{lowest.distance_km:,.0f} km. This ranks routes by distance and cabin only; it is "
                "not a recommendation to fly and says nothing about schedule, price or necessity."
            ),
            methodology_version=METHODOLOGY_VERSION,
            factor_source=FACTOR_SOURCE,
            factor_version=FACTOR_VERSION,
            assumptions=list(ASSUMPTIONS),
            limitations=list(LIMITATIONS),
            created_at=now,
        )

    def methodology(self) -> EcoMethodologyResponse:
        return EcoMethodologyResponse(
            methodology_version=METHODOLOGY_VERSION,
            factor_source=FACTOR_SOURCE,
            factor_version=FACTOR_VERSION,
            units={
                "distance": "kilometres",
                "emissions": "kilograms (CO2 and CO2e reported separately)",
                "intensity": "grams CO2e per passenger-kilometre",
            },
            co2_factor_kg_per_pkm=CO2_FACTOR_KG_PER_PKM,
            co2e_factor_kg_per_pkm=CO2E_FACTOR_KG_PER_PKM,
            cabin_multipliers=dict(CABIN_MULTIPLIERS),
            distance_method="great-circle between city reference points × routing uplift",
            distance_uplift_factor=DISTANCE_UPLIFT,
            per_stop_uplift=PER_STOP_UPLIFT,
            city_reference_points=CITY_POINTS,
            assumptions=list(ASSUMPTIONS),
            limitations=list(LIMITATIONS),
            co2_vs_co2e=(
                "CO2 counts carbon dioxide only. CO2e adds the non-CO2 climate effects of aviation "
                "(radiative forcing) through a multiplier; it is not additional CO2 and the two "
                "numbers are never interchangeable."
            ),
            formula=(
                "kg = distance_km × passengers × cabin_multiplier × (1 + 0.07 × stops) × factor, "
                "where factor is 0.15101 kg CO2/pkm or 0.24587 kg CO2e/pkm for short-haul economy."
            ),
        )

    def _persist(self, request_id: str, payload: EcoEstimateRequest, computed: dict[str, Any]) -> bool:
        if self.database is None or not self.settings.persistence_enabled:
            return False
        try:
            from decimal import Decimal

            from backend.app.database.intelligence_repository import EcoRepository

            with self.database.session() as session:
                EcoRepository(session).record(
                    values={
                        "request_id": request_id,
                        "source_city": payload.source_city,
                        "destination_city": payload.destination_city,
                        "distance_km": Decimal(str(computed["distance_km"])),
                        "cabin": payload.cabin,
                        "aircraft_type": None,
                        "passengers": payload.passengers,
                        "stops": payload.stops,
                        "emissions_kg_co2e": Decimal(str(computed["co2e_kg_per_passenger"])),
                        "grams_per_passenger_km": Decimal(
                            str(computed["grams_co2e_per_passenger_km"])
                        ),
                        "factor_source": "DESNZ/DEFRA-2024 short-haul",
                        "factor_version": FACTOR_VERSION,
                        "data_quality": "approximate",
                    }
                )
            return True
        except Exception as exc:
            log.warning(
                "eco_persist_failed request_id=%s error=%s", request_id, type(exc).__name__
            )
            return False


def new_request_id() -> str:
    return uuid4().hex
