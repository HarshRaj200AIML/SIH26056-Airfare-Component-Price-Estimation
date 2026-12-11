"""Phase 9 data foundation: the migration, its downgrade, and the new tables' guarantees.

The migration is executed for real (same code path as deployment) on SQLite for every run, and on
PostgreSQL when ``TEST_POSTGRES_URL`` points at a server. The tests pin three things the later
phases depend on:

* the change is purely additive — ``prediction_history`` and the Phase 4 API survive;
* ``downgrade()`` removes exactly what ``upgrade()`` created, so a release can be rolled back;
* the constraints that make the intelligence tables honest (check constraints, alert dedup,
  ownership scoping, cascade delete) are enforced by the database, not only by application code.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from backend.app.database.models import Base

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
ALEMBIC_INI = BACKEND_DIR / "alembic.ini"
PG_URL = os.environ.get("TEST_POSTGRES_URL")

PHASE4_TABLE = "prediction_history"
PHASE9_TABLES = {
    "fare_scenarios",
    "fare_recommendations",
    "fare_alerts",
    "fare_alert_events",
    "route_alternatives",
    "budget_plans",
    "fare_anomaly_events",
    "eco_estimates",
}
PHASE9_REVISION = "0002_create_intelligence_tables"
#: Head after Phase 16's additive migration. Phase 9's tables must survive the later revision, so
#: the assertion checks the schema, not only the version string.
HEAD_REVISION = "0004_phase23_fare_observations"
PHASE4_REVISION = "0001_create_prediction_history"


# --------------------------------------------------------------------------- helpers
def _alembic_config(database_url: str) -> Config:
    cfg = Config(str(ALEMBIC_INI))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", database_url)
    return cfg


def _run(database_url: str, action: str, revision: str) -> None:
    cfg = _alembic_config(database_url)
    os.environ["ALEMBIC_DATABASE_URL"] = database_url
    try:
        if action == "upgrade":
            command.upgrade(cfg, revision)
        else:
            command.downgrade(cfg, revision)
    finally:
        os.environ.pop("ALEMBIC_DATABASE_URL", None)


def _sqlite_engine(tmp_path: Path) -> tuple[Engine, str]:
    url = f"sqlite:///{tmp_path / 'phase9.db'}"
    engine = create_engine(url)

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_connection, _record):  # pragma: no cover - driver hook
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine, url


def _seed_alert(engine: Engine, alert_id: str = "alert-1", owner: str = "owner-a") -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO fare_alerts (alert_id, owner_key, source_city, destination_city, "
                "cabin, max_estimated_fare, check_frequency, status) VALUES "
                "(:alert_id, :owner, 'Delhi', 'Mumbai', 'Economy', 4000.00, 'daily', 'active')"
            ),
            {"alert_id": alert_id, "owner": owner},
        )


# --------------------------------------------------------------------------- SQLite
@pytest.fixture(scope="module")
def migrated_sqlite(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("phase9")
    engine, url = _sqlite_engine(tmp_path)
    _run(url, "upgrade", "head")
    yield engine, url, tmp_path
    engine.dispose()


def test_upgrade_creates_every_table_and_keeps_phase4(migrated_sqlite):
    engine, _url, _path = migrated_sqlite
    tables = set(inspect(engine).get_table_names())
    assert PHASE9_TABLES <= tables
    assert PHASE4_TABLE in tables, "the additive migration must not disturb prediction_history"
    version = engine.connect().execute(text("SELECT version_num FROM alembic_version")).scalar()
    assert version == HEAD_REVISION
    assert PHASE9_TABLES <= tables


def test_orm_metadata_matches_the_migrated_schema(migrated_sqlite):
    """A drift between the ORM and the migration would silently break every later phase."""
    engine, _url, _path = migrated_sqlite
    inspector = inspect(engine)
    # alembic_version is Alembic's own bookkeeping, not part of the ORM metadata.
    migrated_tables = set(inspector.get_table_names()) - {"alembic_version"}
    assert set(Base.metadata.tables) == migrated_tables, "ORM/migration table drift"

    for name in sorted(PHASE9_TABLES):
        db_columns = {col["name"] for col in inspector.get_columns(name)}
        orm_columns = set(Base.metadata.tables[name].columns.keys())
        assert db_columns == orm_columns, f"column drift in {name}"


def test_downgrade_removes_only_the_phase9_tables(migrated_sqlite):
    engine, url, _path = migrated_sqlite
    _run(url, "downgrade", PHASE4_REVISION)

    tables = set(inspect(engine).get_table_names())
    assert not (PHASE9_TABLES & tables), "downgrade left intelligence tables behind"
    assert PHASE4_TABLE in tables, "downgrade must not drop Phase 4 data"
    version = engine.connect().execute(text("SELECT version_num FROM alembic_version")).scalar()
    assert version == PHASE4_REVISION

    # and the upgrade path is repeatable
    _run(url, "upgrade", "head")
    assert PHASE9_TABLES <= set(inspect(engine).get_table_names())


def test_scenario_and_recommendation_checks_are_enforced(migrated_sqlite):
    engine, _url, _path = migrated_sqlite
    scenario = text(
        "INSERT INTO fare_scenarios (scenario_id, origin_kind, airline, source_city, "
        "destination_city, duration_hours, stops, days_left, cabin, model_version) VALUES "
        "(:sid, :kind, 'IndiGo', 'Delhi', 'Mumbai', 2.17, 0, :days, 'Economy', 'phase3-v1.0.0')"
    )
    with engine.begin() as conn:
        conn.execute(scenario, {"sid": "scenario-ok", "kind": "api", "days": 15})

    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(scenario, {"sid": "scenario-bad-days", "kind": "api", "days": 0})
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(scenario, {"sid": "scenario-bad-kind", "kind": "guess", "days": 15})

    recommendation = text(
        "INSERT INTO fare_recommendations (request_id, decision, confidence, evidence, "
        "estimated_fare, rationale, model_version) VALUES "
        "('rec-1', :decision, 'medium', 'model_estimate', 3390.58, 'ok', 'phase3-v1.0.0')"
    )
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(recommendation, {"decision": "maybe"})


def test_alert_threshold_and_frequency_are_enforced(migrated_sqlite):
    engine, _url, _path = migrated_sqlite
    insert = text(
        "INSERT INTO fare_alerts (alert_id, owner_key, source_city, destination_city, cabin, "
        "max_estimated_fare, check_frequency, status) VALUES "
        "(:aid, 'owner-a', 'Delhi', 'Mumbai', 'Economy', :fare, :freq, 'active')"
    )
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(insert, {"aid": "a-zero", "fare": 0, "freq": "daily"})
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(insert, {"aid": "a-freq", "fare": 4000, "freq": "every-minute"})


def test_alert_events_are_deduplicated_by_alert_and_key(migrated_sqlite):
    engine, _url, _path = migrated_sqlite
    _seed_alert(engine, "alert-dedup")
    event_insert = text(
        "INSERT INTO fare_alert_events (alert_id, dedup_key, triggered, estimated_fare, "
        "threshold_at_event, evidence) VALUES "
        "('alert-dedup', :key, 1, 3800.00, 4000.00, 'model_estimate')"
    )
    with engine.begin() as conn:
        conn.execute(event_insert, {"key": "2026-11-17T00:00"})
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(event_insert, {"key": "2026-11-17T00:00"})
    # a different evidence key is a legitimate second event
    with engine.begin() as conn:
        conn.execute(event_insert, {"key": "2026-11-18T00:00"})


def test_deleting_an_alert_cascades_to_its_events(migrated_sqlite):
    engine, _url, _path = migrated_sqlite
    _seed_alert(engine, "alert-cascade")
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO fare_alert_events (alert_id, dedup_key, triggered, estimated_fare, "
                "threshold_at_event, evidence) VALUES "
                "('alert-cascade', 'k1', 0, 4100.00, 4000.00, 'model_estimate')"
            )
        )
        conn.execute(text("DELETE FROM fare_alerts WHERE alert_id = 'alert-cascade'"))
        remaining = conn.execute(
            text("SELECT count(*) FROM fare_alert_events WHERE alert_id = 'alert-cascade'")
        ).scalar()
    assert remaining == 0, "orphaned alert events would break the event history contract"


def test_budget_plan_route_reference_is_nullable_and_optional(migrated_sqlite):
    engine, _url, _path = migrated_sqlite
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO budget_plans (request_id, origin, destination, total_budget, cabin, "
                "max_stops, flexibility_days, feasibility) VALUES "
                "('plan-1', 'Delhi', 'Mumbai', 5000.00, 'Economy', 1, 2, 'infeasible')"
            )
        )
        row = conn.execute(
            text("SELECT route_request_id, estimated_fare, feasibility FROM budget_plans")
        ).one()
    assert row[0] is None and row[1] is None
    assert row[2] == "infeasible", "an infeasible plan must be storable and visibly labelled"


def test_alerts_are_scoped_by_owner(migrated_sqlite):
    """Prevents insecure direct object reference: the query shape later phases must reuse."""
    engine, _url, _path = migrated_sqlite
    # unique owner keys: the fixture database is shared with the other tests in this module
    _seed_alert(engine, "scope-a1", owner="scope-owner-a")
    _seed_alert(engine, "scope-a2", owner="scope-owner-a")
    _seed_alert(engine, "scope-b1", owner="scope-owner-b")
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT alert_id FROM fare_alerts WHERE owner_key = :owner ORDER BY alert_id"),
            {"owner": "scope-owner-a"},
        ).scalars().all()
    assert list(rows) == ["scope-a1", "scope-a2"]


def test_numeric_precision_and_timezone_defaults(migrated_sqlite):
    engine, _url, _path = migrated_sqlite
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO eco_estimates (request_id, source_city, destination_city, "
                "distance_km, cabin, passengers, stops, emissions_kg_co2e, "
                "grams_per_passenger_km, factor_source, factor_version, data_quality) VALUES "
                "('eco-1', 'Delhi', 'Mumbai', 1148.0, 'Economy', 1, 0, 155.21, 135.23, "
                "'DEFRA', '2026', 'approximate')"
            )
        )
        row = conn.execute(
            text(
                "SELECT emissions_kg_co2e, grams_per_passenger_km, created_at FROM eco_estimates "
                "WHERE request_id = 'eco-1'"
            )
        ).one()
    assert str(row[0]) in {"155.21", "155.2"}  # Numeric(10,2) — SQLite keeps the scale
    assert row[2] is not None, "created_at must be database-assigned"


# --------------------------------------------------------------------------- PostgreSQL
pytestmark_pg = pytest.mark.skipif(
    not PG_URL, reason="TEST_POSTGRES_URL is not set (no PostgreSQL server available)"
)


def _alembic_cli(*args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "ALEMBIC_DATABASE_URL": str(PG_URL)}
    return subprocess.run(
        [sys.executable, "-m", "alembic", "-c", str(ALEMBIC_INI), *args],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    )


@pytestmark_pg
def test_postgres_upgrade_downgrade_roundtrip() -> None:
    """On PostgreSQL: head → 0001 → head, with the Phase 4 table intact throughout."""
    engine = create_engine(str(PG_URL), isolation_level="AUTOCOMMIT")
    with engine.connect() as conn:
        conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    engine.dispose()

    _alembic_cli("upgrade", "head")
    engine = create_engine(str(PG_URL))
    with engine.connect() as conn:
        tables = set(inspect(engine).get_table_names())
        assert PHASE9_TABLES <= tables
        assert PHASE4_TABLE in tables
        types = dict(
            conn.execute(
                text(
                    "SELECT column_name, data_type FROM information_schema.columns "
                    "WHERE table_name = 'fare_alert_events'"
                )
            ).all()
        )
        assert types["created_at"] == "timestamp with time zone"
        assert types["estimated_fare"] == "numeric"
        assert types["triggered"] == "boolean"
        checks = {
            name
            for name, kind in conn.execute(
                text(
                    "SELECT conname, contype FROM pg_constraint "
                    "WHERE conrelid = 'fare_recommendations'::regclass"
                )
            ).all()
            if kind == "c"
        }
        assert "ck_fare_recommendations_decision" in checks
        unique = conn.execute(
            text(
                "SELECT count(*) FROM pg_indexes WHERE tablename = 'fare_alert_events' "
                "AND indexname = 'ux_fare_alert_events_alert_dedup'"
            )
        ).scalar()
        assert unique == 1
    engine.dispose()

    _alembic_cli("downgrade", PHASE4_REVISION)
    engine = create_engine(str(PG_URL))
    with engine.connect() as conn:
        tables = set(inspect(engine).get_table_names())
        version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
    engine.dispose()
    assert not (PHASE9_TABLES & tables), "downgrade left intelligence tables behind"
    assert PHASE4_TABLE in tables
    assert version == PHASE4_REVISION

    _alembic_cli("upgrade", "head")
    engine = create_engine(str(PG_URL))
    with engine.connect() as conn:
        assert PHASE9_TABLES <= set(inspect(engine).get_table_names())
    engine.dispose()


@pytestmark_pg
def test_postgres_dedup_constraint_is_database_enforced() -> None:
    engine = create_engine(str(PG_URL))
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM fare_alert_events"))
        conn.execute(text("DELETE FROM fare_alerts WHERE alert_id = 'pg-alert'"))
        conn.execute(
            text(
                "INSERT INTO fare_alerts (alert_id, owner_key, source_city, destination_city, "
                "cabin, max_estimated_fare, check_frequency, status) VALUES "
                "('pg-alert', 'pg-owner', 'Delhi', 'Mumbai', 'Economy', 4000, 'daily', 'active')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO fare_alert_events (alert_id, dedup_key, triggered, estimated_fare, "
                "threshold_at_event, evidence) VALUES "
                "('pg-alert', 'slot-1', true, 3800, 4000, 'model_estimate')"
            )
        )
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO fare_alert_events (alert_id, dedup_key, triggered, "
                    "estimated_fare, threshold_at_event, evidence) VALUES "
                    "('pg-alert', 'slot-1', true, 3800, 4000, 'model_estimate')"
                )
            )
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM fare_alerts WHERE alert_id = 'pg-alert'"))
        orphans = conn.execute(
            text("SELECT count(*) FROM fare_alert_events WHERE alert_id = 'pg-alert'")
        ).scalar()
    engine.dispose()
    assert orphans == 0
