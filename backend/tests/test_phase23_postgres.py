"""PostgreSQL integration tests for the Phase 23 observation tables.

Skipped unless ``TEST_POSTGRES_URL`` points at a live server, so the ordinary SQLite suite is
unaffected:

    TEST_POSTGRES_URL=postgresql+psycopg2://airfare:airfare@127.0.0.1:5433/airfare_test \\
        ./.venv/Scripts/python.exe -m pytest backend/tests/test_phase23_postgres.py -v

SQLite cannot reveal a PostgreSQL-specific failure: the unique dedup constraint, ``JSON`` storage
and the Alembic up/down path are all dialect-sensitive. The database is wiped at the start of the
module, so never point this at a database you care about.
"""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.database.models import FareObservation, IngestionJob, IngestionRowIssue

PG_URL = os.environ.get("TEST_POSTGRES_URL")
pytestmark = pytest.mark.skipif(
    not PG_URL, reason="TEST_POSTGRES_URL is not set (no PostgreSQL server available)"
)

REPO_ROOT = Path(__file__).resolve().parents[2]
ALEMBIC_INI = REPO_ROOT / "backend" / "alembic.ini"


def alembic(*args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "ALEMBIC_DATABASE_URL": str(PG_URL)}
    return subprocess.run(
        [sys.executable, "-m", "alembic", "-c", str(ALEMBIC_INI), *args],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
        check=True,
    )


@pytest.fixture(scope="module", autouse=True)
def migrated() -> None:
    engine = create_engine(str(PG_URL), isolation_level="AUTOCOMMIT")
    with engine.connect() as connection:
        connection.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    engine.dispose()
    alembic("upgrade", "head")


def _observation(**overrides) -> FareObservation:
    now = datetime.now(UTC)
    values = {
        "observation_id": "4b1a9f2e-0000-4000-8000-000000000001",
        "source_provider": "csv_upload",
        "source_reference": "PG-1",
        "origin": "Delhi",
        "destination": "Mumbai",
        "airline": "IndiGo",
        "cabin_class": "Economy",
        "observed_fare": Decimal("4280.00"),
        "currency": "INR",
        "observation_timestamp_utc": now - timedelta(days=2),
        "collection_timestamp_utc": now,
        "departure_datetime_utc": now + timedelta(days=9),
        "stops": 0,
        "flight_duration_hours": Decimal("2.17"),
        "data_quality_status": "accepted",
        "provenance_metadata": {"filename": "pg.csv", "source_row": 2},
        "dedup_fingerprint": "f" * 64,
    }
    values.update(overrides)
    return FareObservation(**values)


def test_tables_exist_after_upgrade() -> None:
    engine = create_engine(str(PG_URL))
    tables = set(inspect(engine).get_table_names())
    engine.dispose()
    assert {"fare_observations", "ingestion_jobs", "ingestion_row_issues"} <= tables


def test_unique_fingerprint_prevents_double_counting() -> None:
    engine = create_engine(str(PG_URL))
    with Session(engine) as session:
        session.add(_observation())
        session.commit()

    with Session(engine) as session:
        session.add(_observation(observation_id="4b1a9f2e-0000-4000-8000-000000000002"))
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

    with Session(engine) as session:
        count = session.query(FareObservation).filter_by(dedup_fingerprint="f" * 64).count()
    engine.dispose()
    assert count == 1


def test_json_provenance_and_job_rows_round_trip() -> None:
    engine = create_engine(str(PG_URL))
    with Session(engine) as session:
        job = IngestionJob(
            job_id="4b1a9f2e-0000-4000-8000-0000000000aa",
            owner_key="local",
            provider="csv_upload",
            provider_kind="file_upload",
            status="completed",
            filename="pg.csv",
            file_format="csv",
            size_bytes=128,
            total_rows=1,
            accepted_rows=1,
            created_at=datetime.now(UTC),
        )
        session.add(job)
        session.flush()
        session.add(
            IngestionRowIssue(
                job_id=job.job_id,
                row_number=1,
                source_row=2,
                severity="warning",
                code="UNSUPPORTED_AIRLINE",
                field="airline",
                message="Airline outside the model catalogue.",
                created_at=datetime.now(UTC),
            )
        )
        session.commit()

    with Session(engine) as session:
        stored = session.query(FareObservation).first()
        assert stored is not None
        assert stored.provenance_metadata["filename"] == "pg.csv"
        assert session.query(IngestionRowIssue).count() == 1
    engine.dispose()


def test_downgrade_and_upgrade_round_trip() -> None:
    alembic("downgrade", "0003_phase12_16_integration")
    engine = create_engine(str(PG_URL))
    tables = set(inspect(engine).get_table_names())
    engine.dispose()
    assert "fare_observations" not in tables
    assert "prediction_history" in tables

    alembic("upgrade", "head")
    engine = create_engine(str(PG_URL))
    tables = set(inspect(engine).get_table_names())
    engine.dispose()
    assert "fare_observations" in tables
