"""SQLAlchemy models. Dialect-neutral types so the same schema runs on PostgreSQL and SQLite.

Phase 4 owns ``prediction_history``. Phase 9 adds the *data foundation* for the intelligence
features: each capability persists its own reproducible inputs and outputs, and none of them
duplicates a served prediction.

Conventions carried over from Phase 4 so migrations stay dialect-neutral:

* ``DateTime(timezone=True)`` + ``server_default=func.now()`` — tz-aware, database-assigned;
* ``Numeric`` for money and measurements, never ``Float`` (no binary rounding drift);
* ``CheckConstraint`` declared inline, because SQLite only honours checks at table creation;
* every table has an explicit ``created_at`` index for the paginated read paths;
* public identifiers are ``String(36)`` (uuid4) next to an integer primary key.

Provenance rule: a row records *what produced it* (``method``, ``model_version``, ``data_quality``,
``evidence``, ``factor_source``) so an estimate can never be mistaken for an observation.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Declarative base shared by the ORM and Alembic's autogenerate."""


class TimestampMixin:
    """Database-assigned, tz-aware creation time — the anchor for every ordering and retention rule."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


# --------------------------------------------------------------------------- Phase 4
class PredictionRecord(Base):
    """One served prediction. No personal data is stored — only the model inputs and outputs."""

    __tablename__ = "prediction_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False)
    airline: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source_city: Mapped[str] = mapped_column(String(64), nullable=False)
    destination_city: Mapped[str] = mapped_column(String(64), nullable=False)
    duration_hours: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    stops: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    days_left: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    cabin: Mapped[str] = mapped_column(String(16), nullable=False)
    predicted_fare: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    lower_bound: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    upper_bound: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False)
    latency_ms: Mapped[Decimal | None] = mapped_column(Numeric(10, 3), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (
            f"<PredictionRecord id={self.id} route={self.source_city}-{self.destination_city} "
            f"fare={self.predicted_fare}>"
        )


# --------------------------------------------------------------------------- Phase 9
class FareScenario(TimestampMixin, Base):
    """A reusable what-if input set (decision, calendar, route and budget features).

    Storing the *inputs* once lets several features share one model evaluation instead of
    re-predicting the same row and storing duplicated fares.
    """

    __tablename__ = "fare_scenarios"
    __table_args__ = (
        CheckConstraint("days_left >= 1", name="ck_fare_scenarios_days_left"),
        CheckConstraint("duration_hours > 0", name="ck_fare_scenarios_duration"),
        CheckConstraint("stops >= 0 AND stops <= 3", name="ck_fare_scenarios_stops"),
        CheckConstraint(
            "origin_kind IN ('api', 'calendar', 'route', 'budget')",
            name="ck_fare_scenarios_origin_kind",
        ),
        Index("ix_fare_scenarios_route", "source_city", "destination_city"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scenario_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    # Which feature created it: keeps provenance explicit when the same inputs are reused.
    origin_kind: Mapped[str] = mapped_column(String(16), nullable=False, default="api")
    airline: Mapped[str] = mapped_column(String(64), nullable=False)
    source_city: Mapped[str] = mapped_column(String(64), nullable=False)
    destination_city: Mapped[str] = mapped_column(String(64), nullable=False)
    duration_hours: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    stops: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    days_left: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    cabin: Mapped[str] = mapped_column(String(16), nullable=False)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<FareScenario {self.scenario_id} {self.source_city}-{self.destination_city}>"


class FareRecommendation(TimestampMixin, Base):
    """Buy-now vs wait advice, with the evidence class that produced it."""

    __tablename__ = "fare_recommendations"
    __table_args__ = (
        CheckConstraint(
            "decision IN ('book', 'wait', 'insufficient_evidence')",
            name="ck_fare_recommendations_decision",
        ),
        CheckConstraint(
            "confidence IN ('low', 'medium', 'high', 'unknown')",
            name="ck_fare_recommendations_confidence",
        ),
        CheckConstraint(
            "evidence IN ('model_estimate', 'quoted_fare')",
            name="ck_fare_recommendations_evidence",
        ),
        CheckConstraint("estimated_fare > 0", name="ck_fare_recommendations_fare_positive"),
        CheckConstraint(
            "quoted_fare IS NULL OR quoted_fare > 0", name="ck_fare_recommendations_quoted_positive"
        ),
        Index("ix_fare_recommendations_decision", "decision"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    scenario_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("fare_scenarios.scenario_id", ondelete="SET NULL"), nullable=True
    )
    decision: Mapped[str] = mapped_column(String(24), nullable=False)
    confidence: Mapped[str] = mapped_column(String(12), nullable=False, default="unknown")
    evidence: Mapped[str] = mapped_column(String(24), nullable=False, default="model_estimate")
    estimated_fare: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    lower_bound: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    upper_bound: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    quoted_fare: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    potential_savings: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    risk_preference: Mapped[str | None] = mapped_column(String(12), nullable=True)
    rationale: Mapped[str] = mapped_column(String(512), nullable=False)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )


class FareAlert(Base):
    """A user-configured fare threshold alert.

    ``owner_key`` is an HMAC of the presented API key — the smallest ownership boundary that works
    without inventing user accounts (Phase 9 §security). Every read and write filters on it.
    """

    __tablename__ = "fare_alerts"
    __table_args__ = (
        CheckConstraint("max_estimated_fare > 0", name="ck_fare_alerts_threshold_positive"),
        CheckConstraint(
            "check_frequency IN ('hourly', 'daily', 'weekly')",
            name="ck_fare_alerts_frequency",
        ),
        CheckConstraint(
            "status IN ('active', 'paused', 'expired')", name="ck_fare_alerts_status"
        ),
        Index("ix_fare_alerts_owner_status", "owner_key", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    owner_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source_city: Mapped[str] = mapped_column(String(64), nullable=False)
    destination_city: Mapped[str] = mapped_column(String(64), nullable=False)
    airline: Mapped[str | None] = mapped_column(String(64), nullable=True)
    cabin: Mapped[str] = mapped_column(String(16), nullable=False)
    stops: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    days_left: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=15)
    max_estimated_fare: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    check_frequency: Mapped[str] = mapped_column(String(16), nullable=False, default="daily")
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="active")
    # --- Phase 14 additions (all nullable / defaulted: existing rows stay valid) -------------
    name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    alert_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="predicted_fare_below"
    )
    direction: Mapped[str] = mapped_column(String(8), nullable=False, default="below")
    threshold_fare: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    tolerance_pct: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    cooldown_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=360)
    channel: Mapped[str] = mapped_column(String(16), nullable=False, default="in_app")
    consecutive_failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_notified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class FareAlertEvent(TimestampMixin, Base):
    """One evaluation of one alert.

    ``(alert_id, dedup_key)`` is unique so a re-run of the scheduler, or a second worker racing the
    same slot, cannot notify twice for the same evidence.
    """

    __tablename__ = "fare_alert_events"
    __table_args__ = (
        UniqueConstraint("alert_id", "dedup_key", name="ux_fare_alert_events_alert_dedup"),
        CheckConstraint(
            "evidence IN ('model_estimate', 'observation')", name="ck_fare_alert_events_evidence"
        ),
        CheckConstraint("estimated_fare > 0", name="ck_fare_alert_events_fare_positive"),
        Index("ix_fare_alert_events_alert_created", "alert_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("fare_alerts.alert_id", ondelete="CASCADE"), nullable=False
    )
    dedup_key: Mapped[str] = mapped_column(String(64), nullable=False)
    triggered: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    estimated_fare: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    lower_bound: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    upper_bound: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    threshold_at_event: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    evidence: Mapped[str] = mapped_column(String(24), nullable=False, default="model_estimate")
    detail: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )


class FareAlertNotification(TimestampMixin, Base):
    """One delivery attempt of one triggered alert.

    ``dedup_key`` is unique across the table: re-running an evaluation, or a second worker racing
    the same evidence, cannot deliver the same notification twice. ``status`` records what the
    provider did — ``sent``, ``skipped`` (provider inactive) or ``failed`` — so a silent provider is
    never reported as a delivered message.
    """

    __tablename__ = "fare_alert_notifications"
    __table_args__ = (
        UniqueConstraint("dedup_key", name="ux_fare_alert_notifications_dedup"),
        CheckConstraint(
            "status IN ('sent', 'skipped', 'failed')", name="ck_fare_alert_notifications_status"
        ),
        CheckConstraint(
            "channel IN ('in_app', 'email')", name="ck_fare_alert_notifications_channel"
        ),
        Index("ix_fare_alert_notifications_owner_created", "owner_key", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    notification_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    alert_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("fare_alerts.alert_id", ondelete="CASCADE"), nullable=False
    )
    event_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("fare_alert_events.id", ondelete="SET NULL"), nullable=True
    )
    owner_key: Mapped[str] = mapped_column(String(64), nullable=False)
    channel: Mapped[str] = mapped_column(String(16), nullable=False, default="in_app")
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="sent")
    dedup_key: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(String(512), nullable=False)
    detail: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )


class RouteAlternative(TimestampMixin, Base):
    """A ranked route candidate produced by the alternative-route engine."""

    __tablename__ = "route_alternatives"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('direct', 'connecting', 'alternative_airport')",
            name="ck_route_alternatives_kind",
        ),
        CheckConstraint(
            "data_quality IN ('verified_metadata', 'derived', 'estimated')",
            name="ck_route_alternatives_quality",
        ),
        CheckConstraint("stops >= 0 AND stops <= 3", name="ck_route_alternatives_stops"),
        CheckConstraint("rank >= 1", name="ck_route_alternatives_rank"),
        CheckConstraint("estimated_fare > 0", name="ck_route_alternatives_fare_positive"),
        CheckConstraint(
            "distance_km IS NULL OR distance_km > 0", name="ck_route_alternatives_distance"
        ),
        Index("ix_route_alternatives_pair_rank", "origin", "destination", "rank"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    origin: Mapped[str] = mapped_column(String(64), nullable=False)
    destination: Mapped[str] = mapped_column(String(64), nullable=False)
    via_city: Mapped[str | None] = mapped_column(String(64), nullable=True)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    stops: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    distance_km: Mapped[Decimal | None] = mapped_column(Numeric(7, 1), nullable=True)
    duration_hours: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    estimated_fare: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    lower_bound: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    upper_bound: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    rank: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    data_quality: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )


class BudgetPlan(TimestampMixin, Base):
    """Constraint-based budget optimisation result; ``feasibility`` never hides an infeasible plan."""

    __tablename__ = "budget_plans"
    __table_args__ = (
        CheckConstraint(
            "feasibility IN ('feasible', 'infeasible', 'insufficient_evidence')",
            name="ck_budget_plans_feasibility",
        ),
        CheckConstraint("total_budget > 0", name="ck_budget_plans_budget_positive"),
        CheckConstraint(
            "estimated_fare IS NULL OR estimated_fare > 0", name="ck_budget_plans_fare_positive"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    origin: Mapped[str] = mapped_column(String(64), nullable=False)
    destination: Mapped[str] = mapped_column(String(64), nullable=False)
    total_budget: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    cabin: Mapped[str] = mapped_column(String(16), nullable=False)
    max_stops: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    flexibility_days: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    route_request_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("route_alternatives.request_id", ondelete="SET NULL"), nullable=True
    )
    estimated_fare: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    within_budget: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    feasibility: Mapped[str] = mapped_column(String(24), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )


class FareAnomalyEvent(TimestampMixin, Base):
    """A fare scored against a reference group, with the method and its data sufficiency."""

    __tablename__ = "fare_anomaly_events"
    __table_args__ = (
        CheckConstraint(
            "classification IN ('normal', 'unusual', 'highly_unusual')",
            name="ck_fare_anomaly_events_classification",
        ),
        CheckConstraint(
            "method IN ('robust_z', 'isolation_forest')", name="ck_fare_anomaly_events_method"
        ),
        CheckConstraint(
            "data_sufficiency IN ('sufficient', 'insufficient')",
            name="ck_fare_anomaly_events_sufficiency",
        ),
        CheckConstraint("observed_fare > 0", name="ck_fare_anomaly_events_observed_positive"),
        CheckConstraint("expected_fare > 0", name="ck_fare_anomaly_events_expected_positive"),
        CheckConstraint("score >= 0", name="ck_fare_anomaly_events_score_non_negative"),
        Index("ix_fare_anomaly_events_class_created", "classification", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    airline: Mapped[str] = mapped_column(String(64), nullable=False)
    source_city: Mapped[str] = mapped_column(String(64), nullable=False)
    destination_city: Mapped[str] = mapped_column(String(64), nullable=False)
    cabin: Mapped[str] = mapped_column(String(16), nullable=False)
    stops: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    days_left: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    duration_hours: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    observed_fare: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    expected_fare: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    residual_pct: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    score: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    classification: Mapped[str] = mapped_column(String(20), nullable=False)
    method: Mapped[str] = mapped_column(String(24), nullable=False)
    reference_group: Mapped[str] = mapped_column(String(64), nullable=False)
    reference_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    data_sufficiency: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )


class EcoEstimate(TimestampMixin, Base):
    """Per-passenger emissions estimate with its factor source and quality label."""

    __tablename__ = "eco_estimates"
    __table_args__ = (
        CheckConstraint(
            "data_quality IN ('operational', 'estimated', 'approximate')",
            name="ck_eco_estimates_quality",
        ),
        CheckConstraint("distance_km > 0", name="ck_eco_estimates_distance_positive"),
        CheckConstraint("passengers > 0", name="ck_eco_estimates_passengers_positive"),
        CheckConstraint("stops >= 0 AND stops <= 3", name="ck_eco_estimates_stops"),
        CheckConstraint("emissions_kg_co2e >= 0", name="ck_eco_estimates_emissions_non_negative"),
        Index("ix_eco_estimates_route", "source_city", "destination_city"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    source_city: Mapped[str] = mapped_column(String(64), nullable=False)
    destination_city: Mapped[str] = mapped_column(String(64), nullable=False)
    distance_km: Mapped[Decimal] = mapped_column(Numeric(7, 1), nullable=False)
    cabin: Mapped[str] = mapped_column(String(16), nullable=False)
    aircraft_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    passengers: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    stops: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    emissions_kg_co2e: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    grams_per_passenger_km: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    factor_source: Mapped[str] = mapped_column(String(64), nullable=False)
    factor_version: Mapped[str] = mapped_column(String(24), nullable=False)
    data_quality: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

# --------------------------------------------------------------------------- Phase 23
class FareObservation(TimestampMixin, Base):
    """One *observed* fare, imported from a named source with its provenance intact.

    Distinct from :class:`PredictionRecord` on purpose: a prediction is what the model estimated, an
    observation is what a provider said a fare was at a known moment. Nothing in this table is a live
    quotation — ``data_quality_status`` and ``provenance_metadata`` travel with every row so an
    imported historical record can never be presented as a current price.

    Timestamp semantics are three different facts, never interchangeable:

    * ``observation_timestamp_utc`` — when the fare was *seen* by the provider;
    * ``collection_timestamp_utc`` — when this system *ingested* it;
    * ``booking_datetime_utc`` — when a booking actually *happened* (usually NULL);
    * ``departure_datetime_utc`` — the scheduled *departure* (usually NULL).

    ``dedup_fingerprint`` is a deterministic digest of the provider, itinerary, fare, timestamps and
    source reference. It is unique at the database level, so a re-import cannot double-count a fare
    even if the application-level check races another request.
    """

    __tablename__ = "fare_observations"
    __table_args__ = (
        CheckConstraint("observed_fare > 0", name="ck_fare_observations_fare_positive"),
        CheckConstraint("length(currency) = 3", name="ck_fare_observations_currency_length"),
        CheckConstraint(
            "data_quality_status IN ('accepted', 'warning')",
            name="ck_fare_observations_quality_status",
        ),
        CheckConstraint(
            "stops IS NULL OR (stops >= 0 AND stops <= 3)",
            name="ck_fare_observations_stops",
        ),
        CheckConstraint(
            "flight_duration_hours IS NULL OR flight_duration_hours > 0",
            name="ck_fare_observations_duration",
        ),
        UniqueConstraint("dedup_fingerprint", name="ux_fare_observations_fingerprint"),
        Index("ix_fare_observations_route", "origin", "destination"),
        Index("ix_fare_observations_airline", "airline"),
        Index("ix_fare_observations_cabin", "cabin_class"),
        Index("ix_fare_observations_observed_at", "observation_timestamp_utc"),
        Index("ix_fare_observations_provider", "source_provider"),
        Index("ix_fare_observations_departure", "departure_datetime_utc"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    observation_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    source_provider: Mapped[str] = mapped_column(String(32), nullable=False)
    source_reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    origin: Mapped[str] = mapped_column(String(64), nullable=False)
    destination: Mapped[str] = mapped_column(String(64), nullable=False)
    airline: Mapped[str] = mapped_column(String(64), nullable=False)
    cabin_class: Mapped[str] = mapped_column(String(16), nullable=False)
    observed_fare: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    observation_timestamp_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    collection_timestamp_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    departure_datetime_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    booking_datetime_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    stops: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    flight_duration_hours: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    data_quality_status: Mapped[str] = mapped_column(String(16), nullable=False, default="accepted")
    provenance_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    ingestion_job_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    dedup_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (
            f"<FareObservation {self.observation_id} {self.origin}-{self.destination} "
            f"{self.observed_fare} {self.currency}>"
        )


class IngestionJob(Base):
    """One import attempt (preview or execution) with its row counts and provenance.

    ``status`` is deliberately explicit about a preview: a dry run is recorded for audit but never
    reports rows as imported. ``attempt_count`` makes the bounded retry policy visible instead of
    hiding a transient database failure behind a success.
    """

    __tablename__ = "ingestion_jobs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('preview', 'completed', 'completed_with_rejections', 'failed')",
            name="ck_ingestion_jobs_status",
        ),
        CheckConstraint(
            "provider_kind IN ('file_upload', 'authorized_api')",
            name="ck_ingestion_jobs_provider_kind",
        ),
        CheckConstraint("attempt_count >= 0", name="ck_ingestion_jobs_attempts"),
        Index("ix_ingestion_jobs_owner_created", "owner_key", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    owner_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    provider_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_format: Mapped[str] = mapped_column(String(8), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    blank_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    accepted_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    warning_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rejected_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    inserted_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[str | None] = mapped_column(String(512), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )


class IngestionRowIssue(TimestampMixin, Base):
    """A row-level rejection or warning, traceable to the uploaded file's row number.

    Rejected rows are *reported*, never deleted silently, and the raw fare is not copied here: the
    report carries the code, the field and a human-readable message only.
    """

    __tablename__ = "ingestion_row_issues"
    __table_args__ = (
        CheckConstraint("severity IN ('rejected', 'warning')", name="ck_ingestion_row_issues_sev"),
        CheckConstraint("row_number >= 1", name="ck_ingestion_row_issues_row"),
        Index("ix_ingestion_row_issues_job", "job_id", "row_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ingestion_jobs.job_id", ondelete="CASCADE"), nullable=False
    )
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    source_row: Mapped[int] = mapped_column(Integer, nullable=False)
    severity: Mapped[str] = mapped_column(String(8), nullable=False)
    code: Mapped[str] = mapped_column(String(48), nullable=False)
    field: Mapped[str | None] = mapped_column(String(48), nullable=True)
    message: Mapped[str] = mapped_column(String(512), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
