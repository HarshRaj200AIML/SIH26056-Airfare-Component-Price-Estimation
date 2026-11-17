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

from sqlalchemy import (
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
    max_estimated_fare: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    check_frequency: Mapped[str] = mapped_column(String(16), nullable=False, default="daily")
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="active")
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
