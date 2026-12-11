"""Phase 18 — batch dataset upload, validation, prediction, export.

These tests use the real loaded model. No prediction is mocked: the canonical row is checked against
the same value ``POST /api/v1/predict`` returns, and every row in a report is expected in file order.
"""

from __future__ import annotations

import csv
import io

import pytest
from openpyxl import Workbook, load_workbook

from backend.app.core.config import Settings
from backend.app.core.exceptions import NotFoundError
from backend.app.services.batch_parsing import BatchFileError, parse_dataset
from backend.app.services.batch_service import BatchPredictionService
from backend.app.services.batch_validation import actual_fare_value

BASE = "/api/v1/batch-predictions"

HEADER = (
    "airline,source_city,destination_city,duration,stops,days_left,cabin\n"
)
CANONICAL = "IndiGo,Delhi,Mumbai,2.17,zero,15,Economy\n"


def upload_csv(client, text: str, name: str = "data.csv"):
    return client.post(
        f"{BASE}/upload", files={"file": (name, text.encode("utf-8"), "text/csv")}
    )


def upload_xlsx(client, rows: list[list], name: str = "book.xlsx"):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Input"
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return client.post(
        f"{BASE}/upload",
        files={
            "file": (
                name,
                buffer.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )


def upload_one(client) -> str:
    response = upload_csv(client, HEADER + CANONICAL)
    assert response.status_code == 201, response.text
    return response.json()["job_id"]


# --------------------------------------------------------------------- limits
def test_limits_are_configured_and_finite(client):
    body = client.get(f"{BASE}/limits").json()
    assert body["max_upload_bytes"] > 0
    assert body["max_rows"] > 0
    assert body["max_columns"] > 0
    assert body["max_processing_seconds"] > 0
    assert body["supported_formats"] == [".csv", ".xlsx"]


def test_template_columns_are_the_real_model_schema(client):
    response = client.get(f"{BASE}/template")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    rows = list(csv.reader(io.StringIO(response.text)))
    header = rows[0]
    assert header[:7] == [
        "airline",
        "source_city",
        "destination_city",
        "duration",
        "stops",
        "days_left",
        "cabin",
    ]
    assert header[7:] == ["departure_slot", "arrival_slot"]
    predictor = client.app.state.model_service.ensure_ready()
    for sample in rows[1:]:
        clean, _ = predictor.validate_payload(dict(zip(header, sample, strict=True)))
        assert clean["cabin"] in predictor.schema["categories"]["class"]
    assert response.headers["content-disposition"].endswith('.csv"')


# --------------------------------------------------------------------- upload
def test_csv_upload_reports_every_row_in_file_order(client):
    text = (
        HEADER
        + CANONICAL
        + "IndiGo,Delhi,Delhi,2.17,zero,15,Economy\n"
        + "Vistara,Delhi,Bangalore,3.5,one,abc,Economy\n"
        + "FakeAir,Delhi,Chennai,3.1,zero,15,Economy\n"
        + ",Delhi,Chennai,3.1,zero,7,Business\n"
    )
    body = upload_csv(client, text).json()
    assert body["validation"]["total_rows"] == 5
    assert body["validation"]["valid_rows"] + body["validation"]["warning_rows"] == 1
    assert body["validation"]["invalid_rows"] == 4
    invalid = {row["row_number"]: row for row in body["issues"] if row["status"] == "invalid"}
    assert invalid[2]["issues"][0]["code"] == "SAME_CITY"
    assert invalid[3]["issues"][0]["code"] == "INVALID_NUMBER"
    assert invalid[4]["issues"][0]["code"] == "UNKNOWN_CATEGORY"
    assert invalid[5]["issues"][0]["code"] == "MISSING_FIELD"
    # source_row counts the header as file row 1.
    # Data row n is file row n + 1 because the header occupies file row 1.
    assert [row["source_row"] for row in invalid.values()] == [3, 4, 5, 6]


def test_column_mapping_reports_missing_and_ignores_fare_column(client):
    body = upload_csv(client, HEADER.rstrip("\n") + ",actual_fare\n" + CANONICAL + "4200\n").json()
    mapping = body["mapping"]["mapping"]
    assert mapping["departure_slot"] is None
    assert body["mapping"]["actual_fare_column"] == "actual_fare"
    assert body["mapping"]["extra"] == []
    entries = {entry["input_field"]: entry for entry in body["mapping_entries"]}
    assert entries["airline"]["matched"] is True
    assert entries["departure_slot"]["required"] is False
    assert entries["airline"]["required"] is True


def test_aliases_and_minutes_conversion(client):
    text = (
        "Airline,Origin,Destination,Duration (Minutes),Stops,Days Before Departure,Class\n"
        "Air India,Delhi,Mumbai,180,direct,20,Economy\n"
    )
    body = upload_csv(client, text).json()
    assert body["mapping"]["mapping"]["duration"] == "Duration (Minutes)"
    assert body["mapping"]["conversions"] == ["duration"]
    # No time slots are supplied, so the row is valid-with-warnings, not silently "valid".
    assert body["validation"]["warning_rows"] == 1
    result = client.post(f"{BASE}/{body['job_id']}/predict").json()
    assert result["predicted_rows"] == 1

    direct = client.post(
        "/api/v1/predict",
        json={
            "airline": "Air India",
            "source_city": "Delhi",
            "destination_city": "Mumbai",
            "duration": 3.0,
            "stops": "zero",
            "days_left": 20,
            "cabin": "Economy",
        },
    ).json()
    results = client.get(f"{BASE}/{body['job_id']}/results").json()
    assert results["items"][0]["predicted_fare"] == direct["prediction"]["estimated_fare"]


def test_xlsx_upload_and_hidden_metadata_sheet(client):
    response = upload_xlsx(
        client,
        [
            ["Airline", "Origin", "Destination", "Duration", "Stops", "Days Left", "Cabin"],
            ["Air India", "Delhi", "Mumbai", 3.0, "zero", 20, "Economy"],
        ],
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["file_format"] == "xlsx"
    assert body["sheet_name"] == "Input"
    assert body["validation"]["warning_rows"] == 1


def test_blank_rows_are_counted_not_predicted(client):
    body = upload_csv(client, HEADER + CANONICAL + ",,,,\n").json()
    assert body["validation"]["blank_rows"] == 1
    assert body["validation"]["total_rows"] == 1
    assert body["validation"]["warning_rows"] == 1


@pytest.mark.parametrize(
    ("name", "content", "code"),
    [
        ("data.xls", b"a,b\n1,2\n", "UNSUPPORTED_FILE_TYPE"),
        ("data.xlsm", b"a,b\n1,2\n", "UNSUPPORTED_FILE_TYPE"),
        ("data.exe", b"MZ", "UNSUPPORTED_FILE_TYPE"),
        ("data.zip", b"PK\x03\x04", "UNSUPPORTED_FILE_TYPE"),
        ("data", b"a,b\n1,2\n", "UNSUPPORTED_FILE_TYPE"),
        ("data.csv", b"", "EMPTY_FILE"),
        ("data.csv", HEADER.encode(), "NO_DATA_ROWS"),
        ("data.xlsx", b"not a zip", "CORRUPT_FILE"),
    ],
)
def test_rejected_files(client, name, content, code):
    response = client.post(
        f"{BASE}/upload", files={"file": (name, content, "application/octet-stream")}
    )
    assert response.status_code in (413, 422), response.text
    assert response.json()["error"]["code"] == code


def test_duplicate_and_blank_headers_are_rejected(client):
    duplicate = upload_csv(client, "airline,airline,source_city\nx,y,z\n")
    assert duplicate.json()["error"]["code"] == "DUPLICATE_HEADERS"
    blank = upload_csv(client, "airline,,cabin\nx,y,z\n")
    assert blank.json()["error"]["code"] == "MISSING_HEADERS"


def test_malformed_row_is_rejected_with_its_row_number(client):
    response = upload_csv(client, HEADER + CANONICAL.rstrip("\n") + ",extra,fields\n")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "MALFORMED_ROW"
    assert response.json()["error"]["details"]["row"] == 2


def test_configured_limits_are_enforced(client):
    model = client.app.state.model_service
    row = HEADER + CANONICAL
    small_rows = BatchPredictionService(
        Settings(persistence_enabled=False, batch_max_rows=1), model
    )
    with pytest.raises(BatchFileError) as rows_error:
        small_rows.upload(
            "data.csv", (row + CANONICAL).encode(), "text/csv", "owner"
        )
    assert rows_error.value.code == "TOO_MANY_ROWS"

    small_bytes = BatchPredictionService(
        Settings(persistence_enabled=False, batch_max_upload_bytes=50), model
    )
    with pytest.raises(BatchFileError) as size_error:
        small_bytes.upload("data.csv", row.encode(), "text/csv", "owner")
    assert size_error.value.code == "FILE_TOO_LARGE"
    assert size_error.value.status_code == 413

    small_cells = BatchPredictionService(
        Settings(persistence_enabled=False, batch_max_cell_chars=5), model
    )
    with pytest.raises(BatchFileError) as cell_error:
        small_cells.upload("data.csv", row.encode(), "text/csv", "owner")
    assert cell_error.value.code == "CELL_TOO_LONG"

    small_columns = BatchPredictionService(
        Settings(persistence_enabled=False, batch_max_columns=3), model
    )
    with pytest.raises(BatchFileError) as column_error:
        small_columns.upload("data.csv", row.encode(), "text/csv", "owner")
    assert column_error.value.code == "TOO_MANY_COLUMNS"


# ------------------------------------------------------------------- predict
def test_batch_prediction_matches_the_single_prediction_endpoint(client):
    job_id = upload_one(client)
    summary = client.post(f"{BASE}/{job_id}/predict").json()
    single = client.post(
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
    ).json()
    assert summary["predicted_rows"] == 1
    assert summary["model_version"] == single["model"]["version"]
    row = client.get(f"{BASE}/{job_id}/results").json()["items"][0]
    assert row["predicted_fare"] == single["prediction"]["estimated_fare"] == 3390.58
    assert row["interval_lower"] == single["prediction"]["lower_bound"] == 1519.43
    assert row["interval_upper"] == single["prediction"]["upper_bound"] == 5261.73
    assert row["status"] == "predicted"


def test_prediction_is_idempotent(client):
    job_id = upload_one(client)
    assert client.post(f"{BASE}/{job_id}/predict").json()["already_processed"] is False
    again = client.post(f"{BASE}/{job_id}/predict").json()
    assert again["already_processed"] is True


def test_invalid_rows_are_skipped_but_kept(client):
    text = HEADER + CANONICAL + "IndiGo,Delhi,Delhi,2.17,zero,15,Economy\n"
    job_id = upload_csv(client, text).json()["job_id"]
    summary = client.post(f"{BASE}/{job_id}/predict").json()
    assert summary["predicted_rows"] == 1
    assert summary["invalid_rows"] == 1
    rows = client.get(f"{BASE}/{job_id}/results").json()["items"]
    assert [row["status"] for row in rows] == ["predicted", "invalid"]


def test_processing_time_limit_marks_remaining_rows(client):
    model = client.app.state.model_service
    service = BatchPredictionService(
        Settings(persistence_enabled=False, batch_max_processing_seconds=0), model
    )
    job = service.upload("data.csv", (HEADER + CANONICAL).encode(), "text/csv", "owner")
    service.predict(job.job_id, "owner")
    stored = service.store.get(job.job_id, "owner")
    assert stored.prediction["summary"]["stopped_at_time_limit"] is True
    assert stored.prediction["rows"][0]["status"] == "prediction_failed"
    assert stored.prediction["rows"][0]["issues"][0]["code"] == "PROCESSING_TIME_LIMIT"


def test_optional_actual_fare_evaluation_is_reported(client):
    text = HEADER.rstrip("\n") + ",actual_fare\n" + CANONICAL.rstrip("\n") + ",3390.58\n"
    body = upload_csv(client, text).json()
    assert body["mapping"]["actual_fare_column"] == "actual_fare"
    summary = client.post(
        f"{BASE}/{body['job_id']}/predict",
        json={"include_actual_fare_evaluation": True},
    ).json()
    assert summary["evaluation_enabled"] is True
    row = client.get(f"{BASE}/{body['job_id']}/results").json()["items"][0]
    assert row["actual_fare"] == 3390.58
    assert row["error_pct"] == 0.0


def test_actual_fare_value_ignores_absent_or_invalid_values():
    assert actual_fare_value("") is None
    assert actual_fare_value("nan") is None
    assert actual_fare_value("-4") is None
    assert actual_fare_value("4100.126") == 4100.13


def test_mapping_override_can_point_at_a_renamed_column(client):
    text = (
        "carrier,origin,destination,duration,stops,days_left,cabin\n"
        "IndiGo,Delhi,Mumbai,2.17,zero,15,Economy\n"
    )
    body = upload_csv(client, text).json()
    job_id = body["job_id"]
    response = client.post(
        f"{BASE}/{job_id}/validate", json={"mapping": {"airline": "carrier"}}
    )
    assert response.status_code == 200, response.text
    assert response.json()["mapping"]["mapping"]["airline"] == "carrier"
    assert response.json()["validation"]["warning_rows"] == 1


def test_mapping_override_rejects_a_fare_column(client):
    text = HEADER.rstrip("\n") + ",fare\n" + CANONICAL.rstrip("\n") + ",4000\n"
    job_id = upload_csv(client, text).json()["job_id"]
    response = client.post(
        f"{BASE}/{job_id}/validate", json={"mapping": {"airline": "fare"}}
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "UNSUPPORTED_REQUEST"


# ------------------------------------------------------------------- results
def test_results_support_search_pagination_and_sorting(client):
    rows = "".join(
        f"IndiGo,Delhi,{city},2.17,zero,{15 + index},Economy\n"
        for index, city in enumerate(["Mumbai", "Bangalore", "Chennai"])
    )
    job_id = upload_csv(client, HEADER + rows).json()["job_id"]
    client.post(f"{BASE}/{job_id}/predict")

    page = client.get(f"{BASE}/{job_id}/results?limit=2&offset=0&sort=days_left&order=desc").json()
    assert page["pagination"]["total"] == 3
    assert len(page["items"]) == 2
    assert page["items"][0]["inputs"]["days_left"] == "17"

    found = client.get(f"{BASE}/{job_id}/results?query=chennai").json()
    assert [item["inputs"]["destination_city"] for item in found["items"]] == ["Chennai"]

    rejected = client.get(f"{BASE}/{job_id}/results?sort=secret_column")
    assert rejected.status_code == 422
    assert rejected.json()["error"]["code"] == "UNSUPPORTED_REQUEST"


def test_distribution_uses_real_predictions_only(client):
    job_id = upload_one(client)
    client.post(f"{BASE}/{job_id}/predict")
    summary = client.get(f"{BASE}/{job_id}/results").json()["summary"]
    assert len(summary["distribution"]) == 8
    assert sum(bucket["count"] for bucket in summary["distribution"]) == summary["predicted_rows"]
    assert summary["min_fare"] == summary["max_fare"] == 3390.58


def test_errors_endpoint_lists_reasons_not_rows_to_hide(client):
    text = HEADER + CANONICAL + "IndiGo,Delhi,Delhi,2.17,zero,15,Economy\n"
    job_id = upload_csv(client, text).json()["job_id"]
    body = client.get(f"{BASE}/{job_id}/errors").json()
    assert body["invalid_rows"] == 1
    assert body["error_counts"] == {"SAME_CITY": 1}
    assert body["rows"][0]["issues"][0]["code"] == "SAME_CITY"
    assert body["truncated"] is False


# -------------------------------------------------------------------- export
FORMULA_ROW = "=cmd|' /C calc'!A0,Delhi,Chennai,3.1,zero,7,Business\n"


def test_csv_export_guards_formula_injection(client):
    text = HEADER + CANONICAL + FORMULA_ROW
    job_id = upload_csv(client, text).json()["job_id"]
    client.post(f"{BASE}/{job_id}/predict")
    response = client.get(f"{BASE}/{job_id}/download/csv")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    assert "'=cmd|' /C calc'!A0" in response.text


def test_xlsx_export_has_predictions_invalid_rows_and_metadata(client):
    text = HEADER + CANONICAL + FORMULA_ROW
    job_id = upload_csv(client, text).json()["job_id"]
    client.post(f"{BASE}/{job_id}/predict")
    response = client.get(f"{BASE}/{job_id}/download/xlsx")
    assert response.status_code == 200
    workbook = load_workbook(io.BytesIO(response.content))
    assert workbook.sheetnames == ["Predictions", "Invalid rows", "Metadata"]
    predictions = workbook["Predictions"]
    header = [cell.value for cell in predictions[1]]
    assert header[:4] == ["row_number", "source_row", "airline", "source_city"]
    assert predictions.cell(row=3, column=3).value == "'=cmd|' /C calc'!A0"
    metadata = {row[0].value: row[1].value for row in workbook["Metadata"].iter_rows(min_row=2)}
    assert metadata["Model version"] == "phase3-v1.0.0"
    assert "historical trained model" in metadata["Disclaimer"]
    assert metadata["Total data rows"] == 2


def test_export_requires_a_real_job(client):
    response = client.get(f"{BASE}/deadbeefdeadbeef/download/csv")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


# ----------------------------------------------------------------- ownership
def test_jobs_are_owner_scoped_and_deleted(client):
    job_id = upload_one(client)
    service = client.app.state.batch_service
    with pytest.raises(NotFoundError):
        service.store.get(job_id, "some-other-owner")

    assert client.delete(f"{BASE}/{job_id}").status_code == 204
    assert client.get(f"{BASE}/{job_id}").status_code == 404
    assert client.post(f"{BASE}/{job_id}/predict").status_code == 404


def test_unknown_job_ids_share_one_message(client):
    first = client.get(f"{BASE}/aaaaaaaaaaaaaaaa/results")
    second = client.get(f"{BASE}/bbbbbbbbbbbbbbbb/results")
    assert first.status_code == second.status_code == 404
    assert first.json()["error"]["message"] == second.json()["error"]["message"]


# ------------------------------------------------------------------ parsing
def test_parse_dataset_accepts_a_semicolon_delimiter():
    settings = Settings(persistence_enabled=False)
    dataset = parse_dataset(
        "data.csv",
        b"airline;source_city;destination_city;duration;stops;days_left;cabin\n"
        b"IndiGo;Delhi;Mumbai;2.17;zero;15;Economy\n",
        settings,
        "text/csv",
    )
    assert dataset.headers[0] == "airline"
    assert dataset.rows[0][1] == "Delhi"


def test_mime_type_is_secondary_to_the_checked_content():
    settings = Settings(persistence_enabled=False)
    dataset = parse_dataset(
        "data.csv", HEADER.encode() + CANONICAL.encode(), settings, "application/pdf"
    )
    assert dataset.file_warnings
    assert "content was checked" in dataset.file_warnings[0]


def test_declared_connection_is_closed_for_read_only_workbooks(client):
    # Two uploads in a row must both succeed: a leaked read-only handle would show up on Windows.
    for _ in range(2):
        body = upload_xlsx(
            client,
            [
                ["airline", "source_city", "destination_city", "duration", "stops", "days_left", "cabin"],
                ["IndiGo", "Delhi", "Mumbai", 2.17, "zero", 15, "Economy"],
            ],
        ).json()
        assert body["validation"]["warning_rows"] == 1
