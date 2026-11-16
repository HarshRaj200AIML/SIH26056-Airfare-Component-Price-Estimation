"""create prediction_history

Revision ID: 0001_create_prediction_history
Revises:
Create Date: 2026-11-15
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001_create_prediction_history"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "prediction_history",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
        sa.Column("request_id", sa.String(length=36), nullable=False),
        sa.Column("airline", sa.String(length=64), nullable=False),
        sa.Column("source_city", sa.String(length=64), nullable=False),
        sa.Column("destination_city", sa.String(length=64), nullable=False),
        sa.Column("duration_hours", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("stops", sa.SmallInteger(), nullable=False),
        sa.Column("days_left", sa.SmallInteger(), nullable=False),
        sa.Column("cabin", sa.String(length=16), nullable=False),
        sa.Column("predicted_fare", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("lower_bound", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("upper_bound", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("model_version", sa.String(length=32), nullable=False),
        sa.Column("latency_ms", sa.Numeric(precision=10, scale=3), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        # inline (not op.create_check_constraint): SQLite only supports checks at table creation
        sa.CheckConstraint("days_left >= 1", name="ck_prediction_history_days_left"),
        sa.CheckConstraint("predicted_fare > 0", name="ck_prediction_history_fare_positive"),
    )
    op.create_index(
        "ix_prediction_history_request_id", "prediction_history", ["request_id"], unique=True
    )
    op.create_index(
        "ix_prediction_history_airline", "prediction_history", ["airline"], unique=False
    )
    op.create_index(
        "ix_prediction_history_created_at", "prediction_history", ["created_at"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_prediction_history_created_at", table_name="prediction_history")
    op.drop_index("ix_prediction_history_airline", table_name="prediction_history")
    op.drop_index("ix_prediction_history_request_id", table_name="prediction_history")
    op.drop_table("prediction_history")
