"""Real PostgreSQL integration tests for migrations and persistence.

Skipped unless ``TEST_POSTGRES_URL`` points at a live PostgreSQL server, so the standard SQLite test
run is unaffected:

    TEST_POSTGRES_URL=postgresql+psycopg2://airfare:airfare@127.0.0.1:5433/airfare_test \
        ./.venv/bin/python -m pytest backend/tests/test_postgres_integration.py -v

These tests exist because SQLite cannot reveal transactional/DDL problems. The first test is a
regression test for a defect found in Phase 6: the Alembic advisory lock opened an implicit
transaction, Alembic therefore never committed, and PostgreSQL silently discarded every migration
(no table, no ``alembic_version``) while still exiting 0.
"""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import UTC
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

PG_URL = os.environ.get("TEST_POSTGRES_URL")
pytestmark = pytest.mark.skipif(
    not PG_URL, reason="TEST_POSTGRES_URL is not set (no PostgreSQL server available)"
)

REPO_ROOT = Path(__file__).resolve().parents[2]
ALEMBIC_INI = REPO_ROOT / "backend" / "alembic.ini"


def alembic(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "ALEMBIC_DATABASE_URL": str(PG_URL)}
    return subprocess.run(
        [sys.executable, "-m", "alembic", "-c", str(ALEMBIC_INI), *args],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=check,
    )


@pytest.fixture(scope="module", autouse=True)
def migrated() -> None:
    """Start from an empty schema and migrate to head once for the module."""
    engine = create_engine(str(PG_URL), isolation_level="AUTOCOMMIT")
    with engine.connect() as conn:
        conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    engine.dispose()
    alembic("upgrade", "head")


def test_migration_persists_on_postgresql() -> None:
    """Regression: migrations must be committed, not rolled back at connection close."""
    engine = create_engine(str(PG_URL))
    with engine.connect() as conn:
        table = conn.execute(text("SELECT to_regclass('public.prediction_history')")).scalar()
        version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
    engine.dispose()
    assert table == "prediction_history", "migration DDL was rolled back"
    # head, not a hard-coded revision: Phase 9 added 0002 and this test must track it
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    cfg = Config(str(ALEMBIC_INI))
    cfg.set_main_option("script_location", str(REPO_ROOT / "backend" / "alembic"))
    assert version == ScriptDirectory.from_config(cfg).get_current_head()


def test_schema_types_and_constraints() -> None:
    engine = create_engine(str(PG_URL))
    with engine.connect() as conn:
        columns = dict(
            conn.execute(
                text(
                    "SELECT column_name, data_type FROM information_schema.columns "
                    "WHERE table_name = 'prediction_history'"
                )
            ).all()
        )
        constraints = {
            name
            for name, kind in conn.execute(
                text(
                    "SELECT conname, contype FROM pg_constraint "
                    "WHERE conrelid = 'prediction_history'::regclass"
                )
            ).all()
            if kind == "c"
        }
        indexes = {
            row[0]
            for row in conn.execute(
                text("SELECT indexname FROM pg_indexes WHERE tablename = 'prediction_history'")
            ).all()
        }
    engine.dispose()

    assert columns["created_at"] == "timestamp with time zone"
    assert columns["predicted_fare"] == "numeric"
    assert columns["days_left"] == "smallint"
    assert "ck_prediction_history_days_left" in constraints
    assert "ck_prediction_history_fare_positive" in constraints
    assert {
        "ix_prediction_history_request_id",
        "ix_prediction_history_airline",
        "ix_prediction_history_created_at",
    } <= indexes


def test_unique_request_id_and_check_constraints() -> None:
    engine = create_engine(str(PG_URL))
    values = {
        "request_id": "dup-test",
        "airline": "IndiGo",
        "source_city": "Delhi",
        "destination_city": "Mumbai",
        "duration_hours": 2.17,
        "stops": 0,
        "days_left": 15,
        "cabin": "Economy",
        "predicted_fare": 3390.58,
        "model_version": "phase3-v1.0.0",
    }
    insert = text(
        "INSERT INTO prediction_history (request_id, airline, source_city, destination_city, "
        "duration_hours, stops, days_left, cabin, predicted_fare, model_version) VALUES "
        "(:request_id, :airline, :source_city, :destination_city, :duration_hours, :stops, "
        ":days_left, :cabin, :predicted_fare, :model_version)"
    )
    with engine.begin() as conn:
        conn.execute(insert, values)

    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(insert, values)

    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(insert, {**values, "request_id": "ck-days", "days_left": 0})

    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(insert, {**values, "request_id": "ck-fare", "predicted_fare": 0})

    with engine.begin() as conn:
        conn.execute(text("DELETE FROM prediction_history WHERE request_id = 'dup-test'"))
    engine.dispose()


def test_timestamp_is_timezone_aware_and_autoset() -> None:
    engine = create_engine(str(PG_URL))
    with engine.begin() as conn:
        created = conn.execute(
            text(
                "INSERT INTO prediction_history (request_id, airline, source_city, "
                "destination_city, duration_hours, stops, days_left, cabin, predicted_fare, "
                "model_version) VALUES ('tz-test', 'IndiGo', 'Delhi', 'Mumbai', 2.17, 0, 15, "
                "'Economy', 3390.58, 'phase3-v1.0.0') RETURNING created_at"
            )
        ).scalar_one()
    with engine.connect() as conn:
        stored = conn.execute(
            text("SELECT created_at FROM prediction_history WHERE request_id = 'tz-test'")
        ).scalar_one()
        conn.execute(text("DELETE FROM prediction_history WHERE request_id = 'tz-test'"))
        conn.commit()
    engine.dispose()

    assert created.tzinfo is not None
    assert stored.tzinfo is not None
    assert stored.utcoffset() == UTC.utcoffset(None)


def test_numeric_roundtrip_preserves_two_decimals() -> None:
    engine = create_engine(str(PG_URL))
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO prediction_history (request_id, airline, source_city, "
                "destination_city, duration_hours, stops, days_left, cabin, predicted_fare, "
                "lower_bound, upper_bound, model_version, latency_ms) VALUES "
                "('num-test', 'Vistara', 'Delhi', 'Mumbai', 2.17, 0, 15, 'Economy', "
                "3390.58, 1519.43, 5261.73, 'phase3-v1.0.0', 30.708)"
            )
        )
        row = conn.execute(
            text(
                "SELECT predicted_fare, lower_bound, upper_bound, latency_ms "
                "FROM prediction_history WHERE request_id = 'num-test'"
            )
        ).one()
        conn.execute(text("DELETE FROM prediction_history WHERE request_id = 'num-test'"))
    engine.dispose()
    assert str(row[0]) == "3390.58"
    assert str(row[1]) == "1519.43"
    assert str(row[2]) == "5261.73"
    assert str(row[3]) == "30.708"


def test_rollback_leaves_no_partial_row() -> None:
    engine = create_engine(str(PG_URL))
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO prediction_history (request_id, airline, source_city, "
                    "destination_city, duration_hours, stops, days_left, cabin, predicted_fare, "
                    "model_version) VALUES ('rollback-test', 'IndiGo', 'Delhi', 'Mumbai', 2.17, 0, "
                    "15, 'Economy', 3390.58, 'phase3-v1.0.0')"
                )
            )
            raise RuntimeError("force rollback")
    except RuntimeError:
        pass
    with engine.connect() as conn:
        remaining = conn.execute(
            text("SELECT count(*) FROM prediction_history WHERE request_id = 'rollback-test'")
        ).scalar_one()
    engine.dispose()
    assert remaining == 0


def test_concurrent_writes_over_pool() -> None:
    """20 concurrent inserts through the pool: no lost writes, no leaked connections."""
    from concurrent.futures import ThreadPoolExecutor

    engine = create_engine(str(PG_URL), pool_size=5, max_overflow=5, pool_timeout=10)
    insert = text(
        "INSERT INTO prediction_history (request_id, airline, source_city, destination_city, "
        "duration_hours, stops, days_left, cabin, predicted_fare, model_version) VALUES "
        "(:rid, 'IndiGo', 'Delhi', 'Mumbai', 2.17, 0, 15, 'Economy', 3390.58, 'phase3-v1.0.0')"
    )

    def write(index: int) -> None:
        with engine.begin() as conn:
            conn.execute(insert, {"rid": f"concurrent-{index}"})

    with ThreadPoolExecutor(max_workers=20) as pool:
        list(pool.map(write, range(20)))

    with engine.connect() as conn:
        count = conn.execute(
            text("SELECT count(*) FROM prediction_history WHERE request_id LIKE 'concurrent-%'")
        ).scalar_one()
        conn.execute(text("DELETE FROM prediction_history WHERE request_id LIKE 'concurrent-%'"))
        conn.commit()

    # Measured after the context manager returns its own connection to the pool. A non-zero value
    # here would mean a worker thread leaked a connection (the pool would eventually exhaust).
    checked_out = engine.pool.checkedout()
    engine.dispose()

    assert count == 20
    assert checked_out == 0, "connections were leaked back to the caller"


def test_concurrent_migrations_are_serialised_by_advisory_lock() -> None:
    """Two simultaneous `alembic upgrade head` runs must not corrupt the schema."""
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: alembic("upgrade", "head", check=False), range(2)))

    assert all(result.returncode == 0 for result in results), [
        result.stderr for result in results
    ]

    engine = create_engine(str(PG_URL))
    with engine.connect() as conn:
        assert conn.execute(text("SELECT to_regclass('public.prediction_history')")).scalar()
    engine.dispose()
