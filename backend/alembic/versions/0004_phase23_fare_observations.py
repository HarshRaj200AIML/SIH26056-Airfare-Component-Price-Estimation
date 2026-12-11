"""Phase 23: airfare observation foundation

Additive only. Three new tables (``fare_observations``, ``ingestion_jobs``,
``ingestion_row_issues``) are created and nothing existing is dropped, renamed or narrowed, so the
Phase 4–21 schema and ``prediction_history`` stay untouched.

``downgrade()`` removes exactly what this revision created, in reverse dependency order, and is
exercised by the Phase 23 migration tests on SQLite.

Revision ID: 0004_phase23_fare_observations
Revises: 0003_phase12_16_integration
Create Date: 2026-11-28
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004_phase23_fare_observations"
down_revision = "0003_phase12_16_integration"
branch_labels = None
depends_on = None

OBSERVATIONS = "fare_observations"
JOBS = "ingestion_jobs"
ISSUES = "ingestion_row_issues"


def upgrade() -> None:
    op.create_table(
        OBSERVATIONS,
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("observation_id", sa.String(length=36), nullable=False),
        sa.Column("source_provider", sa.String(length=32), nullable=False),
        sa.Column("source_reference", sa.String(length=128), nullable=True),
        sa.Column("origin", sa.String(length=64), nullable=False),
        sa.Column("destination", sa.String(length=64), nullable=False),
        sa.Column("airline", sa.String(length=64), nullable=False),
        sa.Column("cabin_class", sa.String(length=16), nullable=False),
        sa.Column("observed_fare", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("observation_timestamp_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("collection_timestamp_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("departure_datetime_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("booking_datetime_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("stops", sa.SmallInteger(), nullable=True),
        sa.Column("flight_duration_hours", sa.Numeric(5, 2), nullable=True),
        sa.Column(
            "data_quality_status", sa.String(length=16), nullable=False, server_default="accepted"
        ),
        sa.Column("provenance_metadata", sa.JSON(), nullable=True),
        sa.Column("ingestion_job_id", sa.String(length=36), nullable=True),
        sa.Column("dedup_fingerprint", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("observed_fare > 0", name="ck_fare_observations_fare_positive"),
        sa.CheckConstraint("length(currency) = 3", name="ck_fare_observations_currency_length"),
        sa.CheckConstraint(
            "data_quality_status IN ('accepted', 'warning')",
            name="ck_fare_observations_quality_status",
        ),
        sa.CheckConstraint(
            "stops IS NULL OR (stops >= 0 AND stops <= 3)", name="ck_fare_observations_stops"
        ),
        sa.CheckConstraint(
            "flight_duration_hours IS NULL OR flight_duration_hours > 0",
            name="ck_fare_observations_duration",
        ),
        sa.UniqueConstraint("dedup_fingerprint", name="ux_fare_observations_fingerprint"),
    )
    op.create_index("ix_fare_observations_observation_id", OBSERVATIONS, ["observation_id"], unique=True)
    op.create_index("ix_fare_observations_route", OBSERVATIONS, ["origin", "destination"])
    op.create_index("ix_fare_observations_airline", OBSERVATIONS, ["airline"])
    op.create_index("ix_fare_observations_cabin", OBSERVATIONS, ["cabin_class"])
    op.create_index("ix_fare_observations_observed_at", OBSERVATIONS, ["observation_timestamp_utc"])
    op.create_index("ix_fare_observations_provider", OBSERVATIONS, ["source_provider"])
    op.create_index("ix_fare_observations_departure", OBSERVATIONS, ["departure_datetime_utc"])
    op.create_index("ix_fare_observations_job", OBSERVATIONS, ["ingestion_job_id"])
    op.create_index("ix_fare_observations_created_at", OBSERVATIONS, ["created_at"])

    op.create_table(
        JOBS,
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", sa.String(length=36), nullable=False),
        sa.Column("owner_key", sa.String(length=64), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("provider_kind", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("file_format", sa.String(length=8), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("blank_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("accepted_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("warning_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rejected_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duplicate_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("inserted_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.String(length=512), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "status IN ('preview', 'completed', 'completed_with_rejections', 'failed')",
            name="ck_ingestion_jobs_status",
        ),
        sa.CheckConstraint(
            "provider_kind IN ('file_upload', 'authorized_api')",
            name="ck_ingestion_jobs_provider_kind",
        ),
        sa.CheckConstraint("attempt_count >= 0", name="ck_ingestion_jobs_attempts"),
    )
    op.create_index("ix_ingestion_jobs_job_id", JOBS, ["job_id"], unique=True)
    op.create_index("ix_ingestion_jobs_owner_key", JOBS, ["owner_key"])
    op.create_index("ix_ingestion_jobs_owner_created", JOBS, ["owner_key", "created_at"])
    op.create_index("ix_ingestion_jobs_created_at", JOBS, ["created_at"])

    op.create_table(
        ISSUES,
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "job_id",
            sa.String(length=36),
            sa.ForeignKey(f"{JOBS}.job_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("row_number", sa.Integer(), nullable=False),
        sa.Column("source_row", sa.Integer(), nullable=False),
        sa.Column("severity", sa.String(length=8), nullable=False),
        sa.Column("code", sa.String(length=48), nullable=False),
        sa.Column("field", sa.String(length=48), nullable=True),
        sa.Column("message", sa.String(length=512), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("severity IN ('rejected', 'warning')", name="ck_ingestion_row_issues_sev"),
        sa.CheckConstraint("row_number >= 1", name="ck_ingestion_row_issues_row"),
    )
    op.create_index("ix_ingestion_row_issues_job", ISSUES, ["job_id", "row_number"])
    op.create_index("ix_ingestion_row_issues_created_at", ISSUES, ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_ingestion_row_issues_created_at", table_name=ISSUES)
    op.drop_index("ix_ingestion_row_issues_job", table_name=ISSUES)
    op.drop_table(ISSUES)

    for index_name in (
        "ix_ingestion_jobs_created_at",
        "ix_ingestion_jobs_owner_created",
        "ix_ingestion_jobs_owner_key",
        "ix_ingestion_jobs_job_id",
    ):
        op.drop_index(index_name, table_name=JOBS)
    op.drop_table(JOBS)

    for index_name in (
        "ix_fare_observations_created_at",
        "ix_fare_observations_job",
        "ix_fare_observations_departure",
        "ix_fare_observations_provider",
        "ix_fare_observations_observed_at",
        "ix_fare_observations_cabin",
        "ix_fare_observations_airline",
        "ix_fare_observations_route",
        "ix_fare_observations_observation_id",
    ):
        op.drop_index(index_name, table_name=OBSERVATIONS)
    op.drop_table(OBSERVATIONS)
