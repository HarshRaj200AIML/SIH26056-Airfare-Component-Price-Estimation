"""Phase 12–16 integration: alert lifecycle columns and notification delivery

Additive only. Nothing is dropped, renamed or narrowed, so existing rows in ``fare_alerts`` stay
valid (every new column is nullable or has a server default) and ``prediction_history`` is untouched.

Revision ID: 0003_phase12_16_integration
Revises: 0002_create_intelligence_tables
Create Date: 2026-11-23
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003_phase12_16_integration"
down_revision = "0002_create_intelligence_tables"
branch_labels = None
depends_on = None

ALERTS = "fare_alerts"
NOTIFICATIONS = "fare_alert_notifications"


def upgrade() -> None:
    # --- alert lifecycle / type columns ------------------------------------------------------
    # batch_alter_table keeps the operation portable: SQLite has no ALTER TABLE ... ADD COLUMN
    # with a NOT NULL constraint and no default, and the suite runs this migration on SQLite.
    with op.batch_alter_table(ALERTS, recreate="auto") as batch:
        batch.add_column(sa.Column("name", sa.String(length=64), nullable=True))
        batch.add_column(
            sa.Column(
                "alert_type",
                sa.String(length=32),
                nullable=False,
                server_default="predicted_fare_below",
            )
        )
        batch.add_column(
            sa.Column("direction", sa.String(length=8), nullable=False, server_default="below")
        )
        batch.add_column(sa.Column("stops", sa.SmallInteger(), nullable=False, server_default="0"))
        batch.add_column(
            sa.Column("days_left", sa.SmallInteger(), nullable=False, server_default="15")
        )
        batch.add_column(sa.Column("threshold_fare", sa.Numeric(12, 2), nullable=True))
        batch.add_column(sa.Column("tolerance_pct", sa.Numeric(6, 2), nullable=True))
        batch.add_column(
            sa.Column("cooldown_minutes", sa.Integer(), nullable=False, server_default="360")
        )
        batch.add_column(
            sa.Column("channel", sa.String(length=16), nullable=False, server_default="in_app")
        )
        batch.add_column(
            sa.Column("consecutive_failures", sa.Integer(), nullable=False, server_default="0")
        )
        batch.add_column(sa.Column("last_notified_at", sa.DateTime(timezone=True), nullable=True))

    # --- notification delivery ---------------------------------------------------------------
    op.create_table(
        NOTIFICATIONS,
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
        sa.Column("notification_id", sa.String(length=36), nullable=False),
        sa.Column("alert_id", sa.String(length=36), nullable=False),
        sa.Column("event_id", sa.Integer(), nullable=True),
        sa.Column("owner_key", sa.String(length=64), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("dedup_key", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("body", sa.String(length=512), nullable=False),
        sa.Column("detail", sa.String(length=255), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["alert_id"],
            [f"{ALERTS}.alert_id"],
            name="fk_fare_alert_notifications_alert",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["event_id"],
            ["fare_alert_events.id"],
            name="fk_fare_alert_notifications_event",
            ondelete="SET NULL",
        ),
        sa.UniqueConstraint("dedup_key", name="ux_fare_alert_notifications_dedup"),
        sa.CheckConstraint(
            "status IN ('sent', 'skipped', 'failed')", name="ck_fare_alert_notifications_status"
        ),
        sa.CheckConstraint(
            "channel IN ('in_app', 'email')", name="ck_fare_alert_notifications_channel"
        ),
    )
    op.create_index(
        "ix_fare_alert_notifications_notification_id",
        NOTIFICATIONS,
        ["notification_id"],
        unique=True,
    )
    op.create_index("ix_fare_alert_notifications_created_at", NOTIFICATIONS, ["created_at"])
    op.create_index(
        "ix_fare_alert_notifications_owner_created", NOTIFICATIONS, ["owner_key", "created_at"]
    )
    # Dedup lookups happen on every delivery attempt; the unique constraint already indexes it on
    # PostgreSQL, and SQLite builds an index for UNIQUE as well, so no extra index is added.
    op.create_index("ix_fare_alerts_alert_type", ALERTS, ["alert_type"])


def downgrade() -> None:
    op.drop_index("ix_fare_alerts_alert_type", table_name=ALERTS)
    op.drop_index("ix_fare_alert_notifications_owner_created", table_name=NOTIFICATIONS)
    op.drop_index("ix_fare_alert_notifications_created_at", table_name=NOTIFICATIONS)
    op.drop_index("ix_fare_alert_notifications_notification_id", table_name=NOTIFICATIONS)
    op.drop_table(NOTIFICATIONS)

    with op.batch_alter_table(ALERTS, recreate="auto") as batch:
        for column in (
            "last_notified_at",
            "consecutive_failures",
            "channel",
            "cooldown_minutes",
            "tolerance_pct",
            "threshold_fare",
            "stops",
            "days_left",
            "direction",
            "alert_type",
            "name",
        ):
            batch.drop_column(column)
