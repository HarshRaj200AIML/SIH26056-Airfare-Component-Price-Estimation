"""create the intelligence-platform tables

Adds the Phase 9 data foundation for the eight new capabilities. Nothing here touches
``prediction_history``: the migration is additive, so the existing prediction API keeps working
against the same schema, and ``downgrade()`` removes exactly what this revision created.

Revision ID: 0002_create_intelligence_tables
Revises: 0001_create_prediction_history
Create Date: 2026-11-17
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002_create_intelligence_tables"
down_revision = "0001_create_prediction_history"
branch_labels = None
depends_on = None

# Every table declares its checks inline: SQLite only honours CHECK constraints at table creation,
# and the test suite runs the real migration on SQLite as well as PostgreSQL.
SCENARIOS = "fare_scenarios"
RECOMMENDATIONS = "fare_recommendations"
ALERTS = "fare_alerts"
ALERT_EVENTS = "fare_alert_events"
ROUTES = "route_alternatives"
BUDGETS = "budget_plans"
ANOMALIES = "fare_anomaly_events"
ECO = "eco_estimates"


def _id() -> sa.Column:
    return sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False)


def _created_at() -> sa.Column:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def upgrade() -> None:
    # ---------------------------------------------------------------- scenarios
    op.create_table(
        SCENARIOS,
        _id(),
        sa.Column("scenario_id", sa.String(length=36), nullable=False),
        sa.Column("origin_kind", sa.String(length=16), nullable=False),
        sa.Column("airline", sa.String(length=64), nullable=False),
        sa.Column("source_city", sa.String(length=64), nullable=False),
        sa.Column("destination_city", sa.String(length=64), nullable=False),
        sa.Column("duration_hours", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("stops", sa.SmallInteger(), nullable=False),
        sa.Column("days_left", sa.SmallInteger(), nullable=False),
        sa.Column("cabin", sa.String(length=16), nullable=False),
        sa.Column("model_version", sa.String(length=32), nullable=False),
        _created_at(),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("days_left >= 1", name="ck_fare_scenarios_days_left"),
        sa.CheckConstraint("duration_hours > 0", name="ck_fare_scenarios_duration"),
        sa.CheckConstraint("stops >= 0 AND stops <= 3", name="ck_fare_scenarios_stops"),
        sa.CheckConstraint(
            "origin_kind IN ('api', 'calendar', 'route', 'budget')",
            name="ck_fare_scenarios_origin_kind",
        ),
    )
    op.create_index("ix_fare_scenarios_scenario_id", SCENARIOS, ["scenario_id"], unique=True)
    op.create_index("ix_fare_scenarios_created_at", SCENARIOS, ["created_at"], unique=False)
    op.create_index(
        "ix_fare_scenarios_route", SCENARIOS, ["source_city", "destination_city"], unique=False
    )

    # ----------------------------------------------------------- recommendations
    op.create_table(
        RECOMMENDATIONS,
        _id(),
        sa.Column("request_id", sa.String(length=36), nullable=False),
        sa.Column("scenario_id", sa.String(length=36), nullable=True),
        sa.Column("decision", sa.String(length=24), nullable=False),
        sa.Column("confidence", sa.String(length=12), nullable=False),
        sa.Column("evidence", sa.String(length=24), nullable=False),
        sa.Column("estimated_fare", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("lower_bound", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("upper_bound", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("quoted_fare", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("potential_savings", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("risk_preference", sa.String(length=12), nullable=True),
        sa.Column("rationale", sa.String(length=512), nullable=False),
        sa.Column("model_version", sa.String(length=32), nullable=False),
        _created_at(),
        sa.ForeignKeyConstraint(
            ["scenario_id"], [f"{SCENARIOS}.scenario_id"], name="fk_fare_recommendations_scenario",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "decision IN ('book', 'wait', 'insufficient_evidence')",
            name="ck_fare_recommendations_decision",
        ),
        sa.CheckConstraint(
            "confidence IN ('low', 'medium', 'high', 'unknown')",
            name="ck_fare_recommendations_confidence",
        ),
        sa.CheckConstraint(
            "evidence IN ('model_estimate', 'quoted_fare')",
            name="ck_fare_recommendations_evidence",
        ),
        sa.CheckConstraint("estimated_fare > 0", name="ck_fare_recommendations_fare_positive"),
        sa.CheckConstraint(
            "quoted_fare IS NULL OR quoted_fare > 0", name="ck_fare_recommendations_quoted_positive"
        ),
    )
    op.create_index("ix_fare_recommendations_request_id", RECOMMENDATIONS, ["request_id"], unique=True)
    op.create_index("ix_fare_recommendations_created_at", RECOMMENDATIONS, ["created_at"])
    op.create_index("ix_fare_recommendations_decision", RECOMMENDATIONS, ["decision"])

    # ------------------------------------------------------------------- alerts
    op.create_table(
        ALERTS,
        _id(),
        sa.Column("alert_id", sa.String(length=36), nullable=False),
        sa.Column("owner_key", sa.String(length=64), nullable=False),
        sa.Column("source_city", sa.String(length=64), nullable=False),
        sa.Column("destination_city", sa.String(length=64), nullable=False),
        sa.Column("airline", sa.String(length=64), nullable=True),
        sa.Column("cabin", sa.String(length=16), nullable=False),
        sa.Column("max_estimated_fare", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("check_frequency", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        _created_at(),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("max_estimated_fare > 0", name="ck_fare_alerts_threshold_positive"),
        sa.CheckConstraint(
            "check_frequency IN ('hourly', 'daily', 'weekly')", name="ck_fare_alerts_frequency"
        ),
        sa.CheckConstraint("status IN ('active', 'paused', 'expired')", name="ck_fare_alerts_status"),
    )
    op.create_index("ix_fare_alerts_alert_id", ALERTS, ["alert_id"], unique=True)
    op.create_index("ix_fare_alerts_owner_key", ALERTS, ["owner_key"])
    op.create_index("ix_fare_alerts_created_at", ALERTS, ["created_at"])
    op.create_index("ix_fare_alerts_owner_status", ALERTS, ["owner_key", "status"])

    # ------------------------------------------------------------- alert events
    op.create_table(
        ALERT_EVENTS,
        _id(),
        sa.Column("alert_id", sa.String(length=36), nullable=False),
        sa.Column("dedup_key", sa.String(length=64), nullable=False),
        sa.Column("triggered", sa.Boolean(), nullable=False),
        sa.Column("estimated_fare", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("lower_bound", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("upper_bound", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("threshold_at_event", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("evidence", sa.String(length=24), nullable=False),
        sa.Column("detail", sa.String(length=255), nullable=True),
        _created_at(),
        sa.ForeignKeyConstraint(
            ["alert_id"], [f"{ALERTS}.alert_id"], name="fk_fare_alert_events_alert",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("alert_id", "dedup_key", name="ux_fare_alert_events_alert_dedup"),
        sa.CheckConstraint(
            "evidence IN ('model_estimate', 'observation')", name="ck_fare_alert_events_evidence"
        ),
        sa.CheckConstraint("estimated_fare > 0", name="ck_fare_alert_events_fare_positive"),
    )
    op.create_index("ix_fare_alert_events_created_at", ALERT_EVENTS, ["created_at"])
    op.create_index(
        "ix_fare_alert_events_alert_created", ALERT_EVENTS, ["alert_id", "created_at"]
    )

    # ------------------------------------------------------------------ routes
    op.create_table(
        ROUTES,
        _id(),
        sa.Column("request_id", sa.String(length=36), nullable=False),
        sa.Column("origin", sa.String(length=64), nullable=False),
        sa.Column("destination", sa.String(length=64), nullable=False),
        sa.Column("via_city", sa.String(length=64), nullable=True),
        sa.Column("kind", sa.String(length=24), nullable=False),
        sa.Column("stops", sa.SmallInteger(), nullable=False),
        sa.Column("distance_km", sa.Numeric(precision=7, scale=1), nullable=True),
        sa.Column("duration_hours", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("estimated_fare", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("lower_bound", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("upper_bound", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("rank", sa.SmallInteger(), nullable=False),
        sa.Column("data_quality", sa.String(length=16), nullable=False),
        _created_at(),
        sa.CheckConstraint(
            "kind IN ('direct', 'connecting', 'alternative_airport')",
            name="ck_route_alternatives_kind",
        ),
        sa.CheckConstraint(
            "data_quality IN ('verified_metadata', 'derived', 'estimated')",
            name="ck_route_alternatives_quality",
        ),
        sa.CheckConstraint("stops >= 0 AND stops <= 3", name="ck_route_alternatives_stops"),
        sa.CheckConstraint("rank >= 1", name="ck_route_alternatives_rank"),
        sa.CheckConstraint("estimated_fare > 0", name="ck_route_alternatives_fare_positive"),
        sa.CheckConstraint(
            "distance_km IS NULL OR distance_km > 0", name="ck_route_alternatives_distance"
        ),
    )
    op.create_index("ix_route_alternatives_request_id", ROUTES, ["request_id"], unique=True)
    op.create_index("ix_route_alternatives_created_at", ROUTES, ["created_at"])
    op.create_index("ix_route_alternatives_pair_rank", ROUTES, ["origin", "destination", "rank"])

    # ------------------------------------------------------------------ budgets
    op.create_table(
        BUDGETS,
        _id(),
        sa.Column("request_id", sa.String(length=36), nullable=False),
        sa.Column("origin", sa.String(length=64), nullable=False),
        sa.Column("destination", sa.String(length=64), nullable=False),
        sa.Column("total_budget", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("cabin", sa.String(length=16), nullable=False),
        sa.Column("max_stops", sa.SmallInteger(), nullable=False),
        sa.Column("flexibility_days", sa.SmallInteger(), nullable=False),
        sa.Column("route_request_id", sa.String(length=36), nullable=True),
        sa.Column("estimated_fare", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("within_budget", sa.Boolean(), nullable=True),
        sa.Column("feasibility", sa.String(length=24), nullable=False),
        _created_at(),
        sa.ForeignKeyConstraint(
            ["route_request_id"], [f"{ROUTES}.request_id"], name="fk_budget_plans_route",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "feasibility IN ('feasible', 'infeasible', 'insufficient_evidence')",
            name="ck_budget_plans_feasibility",
        ),
        sa.CheckConstraint("total_budget > 0", name="ck_budget_plans_budget_positive"),
        sa.CheckConstraint(
            "estimated_fare IS NULL OR estimated_fare > 0", name="ck_budget_plans_fare_positive"
        ),
    )
    op.create_index("ix_budget_plans_request_id", BUDGETS, ["request_id"], unique=True)
    op.create_index("ix_budget_plans_created_at", BUDGETS, ["created_at"])

    # --------------------------------------------------------------- anomalies
    op.create_table(
        ANOMALIES,
        _id(),
        sa.Column("request_id", sa.String(length=36), nullable=False),
        sa.Column("airline", sa.String(length=64), nullable=False),
        sa.Column("source_city", sa.String(length=64), nullable=False),
        sa.Column("destination_city", sa.String(length=64), nullable=False),
        sa.Column("cabin", sa.String(length=16), nullable=False),
        sa.Column("stops", sa.SmallInteger(), nullable=False),
        sa.Column("days_left", sa.SmallInteger(), nullable=False),
        sa.Column("duration_hours", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("observed_fare", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("expected_fare", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("residual_pct", sa.Numeric(precision=8, scale=2), nullable=True),
        sa.Column("score", sa.Numeric(precision=8, scale=4), nullable=False),
        sa.Column("classification", sa.String(length=20), nullable=False),
        sa.Column("method", sa.String(length=24), nullable=False),
        sa.Column("reference_group", sa.String(length=64), nullable=False),
        sa.Column("reference_size", sa.Integer(), nullable=False),
        sa.Column("data_sufficiency", sa.String(length=16), nullable=False),
        _created_at(),
        sa.CheckConstraint(
            "classification IN ('normal', 'unusual', 'highly_unusual')",
            name="ck_fare_anomaly_events_classification",
        ),
        sa.CheckConstraint(
            "method IN ('robust_z', 'isolation_forest')", name="ck_fare_anomaly_events_method"
        ),
        sa.CheckConstraint(
            "data_sufficiency IN ('sufficient', 'insufficient')",
            name="ck_fare_anomaly_events_sufficiency",
        ),
        sa.CheckConstraint("observed_fare > 0", name="ck_fare_anomaly_events_observed_positive"),
        sa.CheckConstraint("expected_fare > 0", name="ck_fare_anomaly_events_expected_positive"),
        sa.CheckConstraint("score >= 0", name="ck_fare_anomaly_events_score_non_negative"),
    )
    op.create_index("ix_fare_anomaly_events_request_id", ANOMALIES, ["request_id"], unique=True)
    op.create_index("ix_fare_anomaly_events_created_at", ANOMALIES, ["created_at"])
    op.create_index(
        "ix_fare_anomaly_events_class_created", ANOMALIES, ["classification", "created_at"]
    )

    # -------------------------------------------------------------------- eco
    op.create_table(
        ECO,
        _id(),
        sa.Column("request_id", sa.String(length=36), nullable=False),
        sa.Column("source_city", sa.String(length=64), nullable=False),
        sa.Column("destination_city", sa.String(length=64), nullable=False),
        sa.Column("distance_km", sa.Numeric(precision=7, scale=1), nullable=False),
        sa.Column("cabin", sa.String(length=16), nullable=False),
        sa.Column("aircraft_type", sa.String(length=32), nullable=True),
        sa.Column("passengers", sa.SmallInteger(), nullable=False),
        sa.Column("stops", sa.SmallInteger(), nullable=False),
        sa.Column("emissions_kg_co2e", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("grams_per_passenger_km", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("factor_source", sa.String(length=64), nullable=False),
        sa.Column("factor_version", sa.String(length=24), nullable=False),
        sa.Column("data_quality", sa.String(length=16), nullable=False),
        _created_at(),
        sa.CheckConstraint(
            "data_quality IN ('operational', 'estimated', 'approximate')",
            name="ck_eco_estimates_quality",
        ),
        sa.CheckConstraint("distance_km > 0", name="ck_eco_estimates_distance_positive"),
        sa.CheckConstraint("passengers > 0", name="ck_eco_estimates_passengers_positive"),
        sa.CheckConstraint("stops >= 0 AND stops <= 3", name="ck_eco_estimates_stops"),
        sa.CheckConstraint("emissions_kg_co2e >= 0", name="ck_eco_estimates_emissions_non_negative"),
    )
    op.create_index("ix_eco_estimates_request_id", ECO, ["request_id"], unique=True)
    op.create_index("ix_eco_estimates_created_at", ECO, ["created_at"])
    op.create_index("ix_eco_estimates_route", ECO, ["source_city", "destination_city"])


def downgrade() -> None:
    # Reverse dependency order: children before parents, indexes before their tables.
    op.drop_index("ix_eco_estimates_route", table_name=ECO)
    op.drop_index("ix_eco_estimates_created_at", table_name=ECO)
    op.drop_index("ix_eco_estimates_request_id", table_name=ECO)
    op.drop_table(ECO)

    op.drop_index("ix_fare_anomaly_events_class_created", table_name=ANOMALIES)
    op.drop_index("ix_fare_anomaly_events_created_at", table_name=ANOMALIES)
    op.drop_index("ix_fare_anomaly_events_request_id", table_name=ANOMALIES)
    op.drop_table(ANOMALIES)

    op.drop_index("ix_budget_plans_created_at", table_name=BUDGETS)
    op.drop_index("ix_budget_plans_request_id", table_name=BUDGETS)
    op.drop_table(BUDGETS)

    op.drop_index("ix_route_alternatives_pair_rank", table_name=ROUTES)
    op.drop_index("ix_route_alternatives_created_at", table_name=ROUTES)
    op.drop_index("ix_route_alternatives_request_id", table_name=ROUTES)
    op.drop_table(ROUTES)

    op.drop_index("ix_fare_alert_events_alert_created", table_name=ALERT_EVENTS)
    op.drop_index("ix_fare_alert_events_created_at", table_name=ALERT_EVENTS)
    op.drop_table(ALERT_EVENTS)

    op.drop_index("ix_fare_alerts_owner_status", table_name=ALERTS)
    op.drop_index("ix_fare_alerts_created_at", table_name=ALERTS)
    op.drop_index("ix_fare_alerts_owner_key", table_name=ALERTS)
    op.drop_index("ix_fare_alerts_alert_id", table_name=ALERTS)
    op.drop_table(ALERTS)

    op.drop_index("ix_fare_recommendations_decision", table_name=RECOMMENDATIONS)
    op.drop_index("ix_fare_recommendations_created_at", table_name=RECOMMENDATIONS)
    op.drop_index("ix_fare_recommendations_request_id", table_name=RECOMMENDATIONS)
    op.drop_table(RECOMMENDATIONS)

    op.drop_index("ix_fare_scenarios_route", table_name=SCENARIOS)
    op.drop_index("ix_fare_scenarios_created_at", table_name=SCENARIOS)
    op.drop_index("ix_fare_scenarios_scenario_id", table_name=SCENARIOS)
    op.drop_table(SCENARIOS)
