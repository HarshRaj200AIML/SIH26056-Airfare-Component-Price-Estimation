"""Phase 23 ingestion: CSV/XLSX, validation, duplicates, auth, pagination, provenance.

Every test runs against a real SQLite database migrated with the real Alembic chain, through the same
application factory a deployment uses. Nothing is mocked except the network transport of the
authorized-provider adapter (which has no configured provider to talk to).
"""

from __future__ import annotations

import hashlib
import io
import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text

from backend.app.main import create_app
from backend.app.services.ingestion import AuthorizedApiProviderAdapter
from backend.tests.conftest import make_settings, run_migrations

REPO_ROOT = Path(__file__).resolve().parents[2]
PREFIX = "/api/v1/data-intelligence"
MODEL_PATH = REPO_ROOT / "models" / "phase3" / "best_model.joblib"
EXPECTED_MODEL_SHA = "da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4"

HEADER = (
    "source_provider,source_reference,origin,destination,airline,cabin_class,observed_fare,"
    "currency,observation_timestamp_utc,departure_datetime_utc,booking_datetime_utc,stops,"
    "flight_duration_hours"
)


def row(**overrides: str) -> str:
    base = {
        "source_provider": "csv_upload",
        "source_reference": "REF-1",
        "origin": "Delhi",
        "destination": "Mumbai",
        "airline": "IndiGo",
        "cabin_class": "Economy",
        "observed_fare": "4280.00",
        "currency": "INR",
        "observation_timestamp_utc": "2026-11-01T06:00:00Z",
        "departure_datetime_utc": "2026-11-20T03:30:00Z",
        "booking_datetime_utc": "",
        "stops": "0",
        "flight_duration_hours": "2.17",
    }
    base.update(overrides)
    return ",".join(base[column] for column in HEADER.split(","))


def csv_bytes(*rows: str) -> bytes:
    return (HEADER + "\n" + "\n".join(rows) + "\n").encode("utf-8")


def upload(client: TestClient, content: bytes, filename: str = "observations.csv", provider=None):
    data = {"provider": provider} if provider else None
    return client.post(
        f"{PREFIX}/ingestions",
        files={"file": (filename, content, "text/csv")},
        data=data,
    )


def preview(client: TestClient, content: bytes, filename: str = "observations.csv", provider=None):
    data = {"provider": provider} if provider else None
    return client.post(
        f"{PREFIX}/ingestions/preview",
        files={"file": (filename, content, "text/csv")},
        data=data,
    )


# --------------------------------------------------------------------------- providers
def test_provider_status_is_honest_about_live_data(isolated_client):
    client, _settings = isolated_client
    body = client.get(f"{PREFIX}/providers").json()

    assert body["live_data_available"] is False
    assert body["file_import_available"] is True
    assert "unavailable" in body["message"].lower()
    kinds = {provider["provider_id"]: provider for provider in body["providers"]}
    assert kinds["csv_upload"]["available"] is True
    assert kinds["xlsx_upload"]["available"] is True
    assert kinds["authorized_api"]["available"] is False
    assert kinds["authorized_api"]["configured"] is False
    assert "FARE_PROVIDER_API_ENDPOINT" in kinds["authorized_api"]["required_credentials"]
    # A required-credential list names the variable, never a value.
    assert "Bearer" not in str(body)


def test_authorized_provider_import_is_refused_when_unconfigured(isolated_client):
    client, _settings = isolated_client
    response = client.post(f"{PREFIX}/ingestions/provider")
    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "PROVIDER_NOT_CONFIGURED"
    assert "unavailable" in body["error"]["message"].lower()


def test_authorized_provider_rejects_non_http_endpoint_schemes():
    with pytest.raises(ValueError, match="absolute HTTP or HTTPS URL"):
        AuthorizedApiProviderAdapter._http_get("file:///etc/passwd", {}, timeout=1)


# --------------------------------------------------------------------------- preview
def test_preview_writes_no_observations(isolated_client):
    client, _settings = isolated_client
    response = preview(client, csv_bytes(row()))
    assert response.status_code == 200
    body = response.json()

    assert body["preview_only"] is True
    assert body["inserted_rows"] == 0
    assert body["job"]["status"] == "preview"
    assert body["job"]["counts"]["inserted_rows"] == 0
    assert body["validation"]["accepted_rows"] == 1
    assert client.get(f"{PREFIX}/observations").json()["total"] == 0
    assert client.get(f"{PREFIX}/quality").json()["observations"]["total_observations"] == 0


def test_preview_reports_every_required_column_it_cannot_find(isolated_client):
    client, _settings = isolated_client
    content = b"origin,destination,airline\nDelhi,Mumbai,IndiGo\n"
    response = preview(client, content)
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "SCHEMA_MISMATCH"
    assert "observed_fare" in body["error"]["details"]["missing_columns"]
    assert "currency" in body["error"]["details"]["missing_columns"]


# --------------------------------------------------------------------------- import
def test_import_persists_accepted_and_warning_rows_with_provenance(isolated_client):
    client, _settings = isolated_client
    content = csv_bytes(
        row(source_reference="REF-A"),
        row(
            source_reference="REF-B",
            airline="Emirates",
            origin="Chennai",
            destination="Kolkata",
        ),
    )
    response = upload(client, content)
    assert response.status_code == 201
    body = response.json()
    assert body["inserted_rows"] == 2
    assert body["job"]["status"] == "completed"
    assert body["job"]["counts"]["warning_rows"] == 1

    observations = client.get(f"{PREFIX}/observations").json()
    assert observations["total"] == 2
    for item in observations["items"]:
        assert item["is_live"] is False
        assert item["data_classification"] == "imported_historical"
        assert item["provenance_metadata"]["filename"] == "observations.csv"
        assert item["provenance_metadata"]["source_row"] >= 2
        assert item["currency"] == "INR"

    warned = next(
        item for item in observations["items"] if item["airline"] == "Emirates"
    )
    assert warned["data_quality_status"] == "warning"


def test_import_counts_add_up(isolated_client):
    client, _settings = isolated_client
    content = csv_bytes(
        row(source_reference="OK-1"),
        row(source_reference="BAD-1", observed_fare="-5"),
        row(source_reference="OK-1"),  # exact in-file duplicate
    )
    body = upload(client, content).json()
    validation = body["validation"]
    assert (
        validation["accepted_rows"]
        + validation["warning_rows"]
        + validation["rejected_rows"]
        + validation["duplicate_rows"]
        == validation["total_rows"]
    )
    assert validation["duplicate_rows"] == 1
    assert body["job"]["counts"]["duplicate_rows"] == 1


def test_reimport_is_idempotent(isolated_client):
    client, _settings = isolated_client
    content = csv_bytes(row(source_reference="REF-ONCE"))
    first = upload(client, content).json()
    second = upload(client, content).json()

    assert first["inserted_rows"] == 1
    assert second["inserted_rows"] == 0
    assert second["job"]["status"] == "completed_with_rejections"
    assert second["validation"]["duplicate_rows"] == 1
    assert client.get(f"{PREFIX}/observations").json()["total"] == 1


def test_rejected_rows_are_reported_with_their_file_rows(isolated_client):
    client, _settings = isolated_client
    content = csv_bytes(
        row(source_reference="REF-VALID"),
        row(source_reference="REF-BAD-CURRENCY", currency="XXX"),
        row(source_reference="REF-ZERO-FARE", observed_fare="0"),
        row(source_reference="REF-BAD-TS", observation_timestamp_utc="not-a-date"),
    )
    body = upload(client, content).json()
    assert body["inserted_rows"] == 1
    assert body["validation"]["rejected_rows"] == 3

    report = client.get(
        f"{PREFIX}/ingestions/{body['job']['job_id']}/report"
    ).json()
    codes = {issue["code"] for issue in report["issues"]}
    assert {"INVALID_CURRENCY", "NON_POSITIVE_FARE", "INVALID_TIMESTAMP"} <= codes
    rejected_rows = {issue["source_row"] for issue in report["issues"]}
    assert rejected_rows == {3, 4, 5}


def test_impossible_timestamp_ordering_is_rejected(isolated_client):
    client, _settings = isolated_client
    content = csv_bytes(
        # Departure before the fare was observed.
        row(
            source_reference="REF-ORDER-1",
            observation_timestamp_utc="2026-11-20T06:00:00Z",
            departure_datetime_utc="2026-11-10T06:00:00Z",
        ),
        # Booking before the fare was observed.
        row(
            source_reference="REF-ORDER-2",
            observation_timestamp_utc="2026-11-20T06:00:00Z",
            departure_datetime_utc="2026-12-05T06:00:00Z",
            booking_datetime_utc="2026-11-01T06:00:00Z",
        ),
        # Observation in the future.
        row(
            source_reference="REF-FUTURE",
            observation_timestamp_utc="2099-01-01T00:00:00Z",
            departure_datetime_utc="2099-02-01T00:00:00Z",
        ),
    )
    body = upload(client, content).json()
    assert body["inserted_rows"] == 0
    codes = set(body["validation"]["error_counts"])
    assert {"IMPOSSIBLE_ORDERING", "FUTURE_OBSERVATION"} <= codes
    assert client.get(f"{PREFIX}/observations").json()["total"] == 0


def test_naive_timestamp_is_recorded_as_utc_with_a_warning(isolated_client):
    client, _settings = isolated_client
    body = upload(client, csv_bytes(row(observation_timestamp_utc="2026-11-01 06:00:00"))).json()
    assert body["inserted_rows"] == 1
    assert body["validation"]["warning_rows"] == 1

    item = client.get(f"{PREFIX}/observations").json()["items"][0]
    assert item["observation_timestamp_utc"] == "2026-11-01T06:00:00Z"
    assert item["data_quality_status"] == "warning"


def test_duration_minutes_column_is_converted_and_reported(isolated_client):
    client, _settings = isolated_client
    header = HEADER.replace(
        "flight_duration_hours", "duration_minutes"
    )
    cells = row().split(",")
    cells[-1] = "130"
    content = (header + "\n" + ",".join(cells) + "\n").encode("utf-8")
    body = preview(client, content).json()
    assert "duration_minutes_to_hours" in body["mapping"]["conversions"]

    upload(client, content)
    item = client.get(f"{PREFIX}/observations").json()["items"][0]
    assert item["flight_duration_hours"] == pytest.approx(2.17, abs=0.01)


# --------------------------------------------------------------------------- xlsx
def test_xlsx_ingestion_round_trip(isolated_client):
    client, _settings = isolated_client
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    headers = HEADER.split(",")
    sheet.append(headers)
    sheet.append([value for value in row(source_reference="XLSX-1").split(",")])
    sheet.append([value for value in row(source_reference="XLSX-2", airline="Vistara").split(",")])
    buffer = io.BytesIO()
    workbook.save(buffer)

    response = client.post(
        f"{PREFIX}/ingestions",
        files={
            "file": (
                "observations.xlsx",
                buffer.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["inserted_rows"] == 2
    assert client.get(f"{PREFIX}/observations").json()["total"] == 2


def test_provider_file_mismatch_is_rejected(isolated_client):
    client, _settings = isolated_client
    response = upload(client, csv_bytes(row()), provider="xlsx_upload")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "PROVIDER_FILE_MISMATCH"


def test_unknown_provider_is_rejected(isolated_client):
    client, _settings = isolated_client
    response = upload(client, csv_bytes(row()), provider="scraper_9000")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "UNSUPPORTED_REQUEST"


def test_empty_and_wrong_extension_files_are_rejected(isolated_client):
    client, _settings = isolated_client
    empty = upload(client, b"")
    assert empty.status_code == 422
    assert empty.json()["error"]["code"] == "EMPTY_FILE"

    wrong = upload(client, b"a,b\n1,2\n", filename="observations.txt")
    assert wrong.status_code == 422
    assert wrong.json()["error"]["code"] == "UNSUPPORTED_REQUEST"


# --------------------------------------------------------------------------- reads
def test_observation_search_filters_and_paginates(isolated_client):
    client, _settings = isolated_client
    content = csv_bytes(
        row(source_reference="P1", origin="Delhi", destination="Mumbai"),
        row(
            source_reference="P2",
            origin="Delhi",
            destination="Mumbai",
            cabin_class="Business",
            observed_fare="24500",
        ),
        row(
            source_reference="P3",
            origin="Mumbai",
            destination="Bangalore",
            airline="Vistara",
        ),
    )
    upload(client, content)

    page = client.get(f"{PREFIX}/observations", params={"limit": 1, "offset": 0}).json()
    assert page["total"] == 3
    assert len(page["items"]) == 1

    business = client.get(
        f"{PREFIX}/observations", params={"cabin_class": "Business"}
    ).json()
    assert business["total"] == 1
    assert business["items"][0]["cabin_class"] == "Business"

    route = client.get(
        f"{PREFIX}/observations",
        params={"origin": "Delhi", "destination": "Mumbai"},
    ).json()
    assert route["total"] == 2

    windowed = client.get(
        f"{PREFIX}/observations",
        params={"observed_from": "2026-11-01T00:00:00Z", "observed_to": "2026-11-01T23:59:59Z"},
    ).json()
    assert windowed["total"] == 3

    fare_filtered = client.get(
        f"{PREFIX}/observations", params={"min_fare": 5000}
    ).json()
    assert fare_filtered["total"] == 1
    assert fare_filtered["items"][0]["cabin_class"] == "Business"


def test_fare_history_aggregates_imported_observations(isolated_client):
    client, _settings = isolated_client
    content = csv_bytes(
        row(source_reference="H1", observed_fare="4000", observation_timestamp_utc="2026-10-02T06:00:00Z", departure_datetime_utc="2026-11-20T06:00:00Z"),
        row(source_reference="H2", observed_fare="5000", observation_timestamp_utc="2026-10-20T06:00:00Z", departure_datetime_utc="2026-11-20T06:00:00Z"),
        row(source_reference="H3", observed_fare="6000", observation_timestamp_utc="2026-11-05T06:00:00Z", departure_datetime_utc="2026-12-20T06:00:00Z"),
    )
    upload(client, content)

    body = client.get(
        f"{PREFIX}/fare-history",
        params={"origin": "Delhi", "destination": "Mumbai"},
    ).json()
    assert len(body["points"]) == 3
    assert body["summary"]["observations"] == 3
    assert body["summary"]["median_fare"] == pytest.approx(5000.0)
    assert body["summary"]["currency"] == "INR"
    assert {month["period"] for month in body["monthly"]} == {"2026-10", "2026-11"}
    assert body["mixed_currency"] is False

    empty = client.get(
        f"{PREFIX}/fare-history", params={"origin": "Goa", "destination": "Delhi"}
    ).json()
    assert empty["points"] == []
    assert empty["summary"] is None


def test_mixed_currency_history_suppresses_aggregates(isolated_client):
    client, _settings = isolated_client
    upload(
        client,
        csv_bytes(
            row(source_reference="C1", currency="INR"),
            row(source_reference="C2", currency="USD", observed_fare="52"),
        ),
    )
    body = client.get(
        f"{PREFIX}/fare-history", params={"origin": "Delhi", "destination": "Mumbai"}
    ).json()
    assert body["mixed_currency"] is True
    assert body["summary"] is None
    assert body["monthly"] == []
    assert "mixed currencies" in body["note"].lower()


def test_ingestion_history_and_job_status_are_paginated(isolated_client):
    client, _settings = isolated_client
    imported = upload(client, csv_bytes(row(source_reference="J1"))).json()
    preview(client, csv_bytes(row(source_reference="J2")))

    page = client.get(f"{PREFIX}/ingestions", params={"limit": 1}).json()
    assert page["total"] == 2
    assert len(page["items"]) == 1

    job_id = imported["job"]["job_id"]
    status = client.get(f"{PREFIX}/ingestions/{job_id}").json()
    assert status["job_id"] == job_id
    assert status["status"] == "completed"
    assert status["counts"]["inserted_rows"] == 1
    assert status["attempt_count"] == 1

    newest = client.get(f"{PREFIX}/ingestions").json()["items"][0]
    assert newest["status"] == "preview"
    assert newest["counts"]["inserted_rows"] == 0


def test_unknown_job_returns_404(isolated_client):
    client, _settings = isolated_client
    missing = client.get(f"{PREFIX}/ingestions/{'a' * 36}")
    assert missing.status_code == 404
    report = client.get(f"{PREFIX}/ingestions/{'a' * 36}/report")
    assert report.status_code == 404


def test_quality_summary_structure(isolated_client):
    client, _settings = isolated_client
    upload(client, csv_bytes(row(), row(source_reference="BAD", currency="ZZZ")))
    body = client.get(f"{PREFIX}/quality").json()

    assert body["observations"]["total_observations"] == 1
    assert body["observations"]["by_provider"] == {"csv_upload": 1}
    assert body["observations"]["route_count"] == 1
    assert body["ingestion"]["jobs_total"] == 1
    assert body["ingestion"]["rejected_by_code"]["INVALID_CURRENCY"] == 1
    checks = {check["code"] for check in body["checks"]}
    assert {"DUPLICATE_OBSERVATION", "OUTLIER_FARE", "IMPOSSIBLE_ORDERING"} <= checks


# --------------------------------------------------------------------------- security
def test_api_key_is_required_when_configured(tmp_path):
    settings = make_settings(tmp_path, api_key="phase23-test-key")
    run_migrations(settings.database_url)
    with TestClient(create_app(settings)) as client:
        assert client.get(f"{PREFIX}/providers").status_code == 401
        assert client.get(f"{PREFIX}/observations").status_code == 401
        assert upload(client, csv_bytes(row())).status_code == 401

        headers = {"X-API-Key": "phase23-test-key"}
        assert client.get(f"{PREFIX}/providers", headers=headers).status_code == 200
        assert upload(client, csv_bytes(row()), provider=None).status_code == 401
        accepted = client.post(
            f"{PREFIX}/ingestions",
            files={"file": ("observations.csv", csv_bytes(row()), "text/csv")},
            headers=headers,
        )
        assert accepted.status_code == 201


def test_owner_scoped_jobs_are_invisible_to_another_key(tmp_path):
    first = make_settings(tmp_path, api_key="key-one")
    run_migrations(first.database_url)
    with TestClient(create_app(first)) as client:
        created = client.post(
            f"{PREFIX}/ingestions",
            files={"file": ("observations.csv", csv_bytes(row()), "text/csv")},
            headers={"X-API-Key": "key-one"},
        )
        assert created.status_code == 201
        job_id = created.json()["job"]["job_id"]

    second = make_settings(tmp_path, api_key="key-two")
    with TestClient(create_app(second)) as client:
        headers = {"X-API-Key": "key-two"}
        assert client.get(f"{PREFIX}/ingestions/{job_id}", headers=headers).status_code == 404
        assert client.get(f"{PREFIX}/ingestions", headers=headers).json()["total"] == 0


def test_persistence_disabled_is_reported_not_faked(tmp_path):
    settings = make_settings(tmp_path, persistence_enabled=False)
    run_migrations(settings.database_url)
    with TestClient(create_app(settings)) as client:
        # Provider status still answers: it needs no database.
        assert client.get(f"{PREFIX}/providers").status_code == 200
        for response in (
            client.get(f"{PREFIX}/observations"),
            client.get(f"{PREFIX}/ingestions"),
            upload(client, csv_bytes(row())),
            preview(client, csv_bytes(row())),
        ):
            assert response.status_code == 503
            assert response.json()["error"]["code"] == "DATABASE_UNAVAILABLE"


def test_formula_injection_payloads_are_stored_as_inert_text(isolated_client):
    client, _settings = isolated_client
    payload = "=cmd|' /C calc'!A0"
    body = upload(
        client,
        csv_bytes(
            row(source_reference=payload, airline=payload),
            row(source_reference="REF-EQUATION", observed_fare="=1+1"),
        ),
    ).json()
    assert body["inserted_rows"] == 1
    assert body["validation"]["rejected_rows"] == 1

    item = client.get(f"{PREFIX}/observations").json()["items"][0]
    assert item["source_reference"] == payload
    assert isinstance(item["source_reference"], str)
    assert "cmd|" in item["airline"]
    # The stored text is never executed, only returned as JSON.
    assert isinstance(item["observed_fare"], float)


def test_responses_do_not_leak_secrets_or_paths(isolated_client):
    client, settings = isolated_client
    upload(client, csv_bytes(row()))
    bodies = []
    for suffix in ("providers", "quality", "observations", "ingestions"):
        response = client.get(f"{PREFIX}/{suffix}")
        assert response.status_code == 200
        bodies.append(response.text.lower())
    joined = "\n".join(bodies)
    # Variable *names* (FARE_PROVIDER_API_KEY) are expected in the required-credentials list; an
    # actual credential value, a filesystem path or a driver message is not.
    for forbidden in ("bearer ", "c:\\", "traceback", "sqlalchemy", "postgresql+"):
        assert forbidden not in joined
    assert settings.api_key is None or str(settings.api_key) not in joined


def test_control_characters_in_a_reference_are_rejected(isolated_client):
    client, _settings = isolated_client
    body = upload(client, csv_bytes(row(source_reference="REF\x01X"))).json()
    assert body["inserted_rows"] == 0
    assert "INVALID_TEXT" in body["validation"]["error_counts"]


# --------------------------------------------------------------------------- integrity
def test_original_phase3_model_is_unchanged():
    digest = hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest()
    assert digest == EXPECTED_MODEL_SHA


def test_prediction_api_still_works_after_phase23(isolated_client):
    client, _settings = isolated_client
    response = client.post(
        "/api/v1/predict",
        json={
            "airline": "IndiGo",
            "source_city": "Delhi",
            "destination_city": "Mumbai",
            "duration": 2.17,
            "stops": "zero",
            "days_left": 15,
            "cabin": "Economy",
        },
    )
    assert response.status_code == 200
    assert response.json()["prediction"]["estimated_fare"] > 0


def test_migration_upgrade_and_downgrade_round_trip(tmp_path):
    url = f"sqlite:///{tmp_path / 'migration.db'}"
    cfg = Config(str(REPO_ROOT / "backend" / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "backend" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    os.environ["ALEMBIC_DATABASE_URL"] = url
    try:
        command.upgrade(cfg, "head")
        engine = create_engine(url)
        tables = set(inspect(engine).get_table_names())
        assert {"fare_observations", "ingestion_jobs", "ingestion_row_issues"} <= tables
        with engine.connect() as connection:
            revision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
        assert revision == "0004_phase23_fare_observations"

        command.downgrade(cfg, "0003_phase12_16_integration")
        tables = set(inspect(engine).get_table_names())
        assert "fare_observations" not in tables
        assert "ingestion_jobs" not in tables
        assert "ingestion_row_issues" not in tables
        # The Phase 4 table survives a downgrade of this revision.
        assert "prediction_history" in tables

        command.upgrade(cfg, "head")
        assert "fare_observations" in set(inspect(engine).get_table_names())
        engine.dispose()
    finally:
        os.environ.pop("ALEMBIC_DATABASE_URL", None)


def test_observation_table_has_the_documented_indexes(isolated_client):
    _client, settings = isolated_client
    engine = create_engine(settings.database_url)
    try:
        names = {index["name"] for index in inspect(engine).get_indexes("fare_observations")}
    finally:
        engine.dispose()
    for expected in (
        "ix_fare_observations_route",
        "ix_fare_observations_airline",
        "ix_fare_observations_cabin",
        "ix_fare_observations_observed_at",
        "ix_fare_observations_provider",
        "ix_fare_observations_departure",
    ):
        assert expected in names
