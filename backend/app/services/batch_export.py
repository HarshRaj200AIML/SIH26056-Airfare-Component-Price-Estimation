"""CSV and XLSX export for batch prediction results.

Two hard rules:

* every text cell is guarded against spreadsheet formula injection — user data is untrusted, and a
  cell starting with ``=``, ``+``, ``-`` or ``@`` is a formula to Excel, not a value;
* numeric predictions are written as numbers with a number format, never as a string that could be
  interpreted as a formula.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any

from backend.app.services.batch_store import BatchJob

DISCLAIMER = (
    "Predictions are generated using the historical trained model. They are estimates, not live "
    "airline ticket prices or booking guarantees."
)
INTERVAL_NOTE = (
    "The interval is the model's empirical split-conformal error band for the cabin. It is not a "
    "guaranteed minimum or maximum fare."
)

STATUS_LABEL = {
    "valid": "valid (not predicted)",
    "warning": "valid with warnings (not predicted)",
    "invalid": "invalid",
    "predicted": "predicted",
    "prediction_failed": "prediction failed",
}

#: (header, kind) — kind drives number vs text formatting.
RESULT_COLUMNS: tuple[tuple[str, str], ...] = (
    ("row_number", "int"),
    ("source_row", "int"),
    ("airline", "text"),
    ("source_city", "text"),
    ("destination_city", "text"),
    ("cabin", "text"),
    ("stops", "text"),
    ("days_left", "text"),
    ("duration_hours", "text"),
    ("departure_slot", "text"),
    ("arrival_slot", "text"),
    ("predicted_fare_inr", "money"),
    ("interval_lower_inr", "money"),
    ("interval_upper_inr", "money"),
    ("status", "text"),
    ("model_version", "text"),
    ("issues", "text"),
    ("warnings", "text"),
)

DANGEROUS_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def guard_text(value: Any) -> str:
    """Neutralise a value a spreadsheet would treat as a formula."""
    text = "" if value is None else str(value)
    if text.lstrip()[:1] in DANGEROUS_PREFIXES:
        return "'" + text
    return text


def _duration_hours(row: dict[str, Any]) -> Any:
    payload = row.get("payload") or {}
    duration = payload.get("duration")
    return round(float(duration), 2) if isinstance(duration, (int, float)) else ""


def _issue_text(row: dict[str, Any]) -> str:
    return "; ".join(
        f"{issue['code']}: {issue['message']}" for issue in row.get("issues", [])
    )


def result_values(job: BatchJob, row: dict[str, Any], evaluation: bool) -> list[Any]:
    inputs = row.get("inputs", {})
    values: list[Any] = [
        row["row_number"],
        row["source_row"],
        guard_text(inputs.get("airline")),
        guard_text(inputs.get("source_city")),
        guard_text(inputs.get("destination_city")),
        guard_text(inputs.get("cabin")),
        guard_text(inputs.get("stops")),
        guard_text(inputs.get("days_left")),
        _duration_hours(row),
        guard_text(inputs.get("departure_slot")),
        guard_text(inputs.get("arrival_slot")),
        row.get("predicted_fare"),
        row.get("interval_lower"),
        row.get("interval_upper"),
        STATUS_LABEL.get(row["status"], row["status"]),
        guard_text(row.get("model_version")),
        guard_text(_issue_text(row)),
        guard_text("; ".join(row.get("warnings", []))),
    ]
    if evaluation:
        values.extend([row.get("actual_fare"), row.get("error_pct")])
    return values


def _header(evaluation: bool) -> list[str]:
    header = [name for name, _ in RESULT_COLUMNS]
    if evaluation:
        header.extend(["actual_fare_inr", "error_vs_actual_pct"])
    return header


def _rows_for(job: BatchJob) -> list[dict[str, Any]]:
    if job.prediction:
        return list(job.prediction["rows"])
    return list(job.validation)


def build_csv(job: BatchJob) -> bytes:
    evaluation = bool(job.prediction and job.prediction.get("evaluation_enabled"))
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(_header(evaluation))
    for row in _rows_for(job):
        writer.writerow(result_values(job, row, evaluation))
    return buffer.getvalue().encode("utf-8")


def build_error_csv(job: BatchJob) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(
        [
            "row_number",
            "source_row",
            "status",
            "issue_code",
            "field",
            "message",
            "airline",
            "source_city",
            "destination_city",
            "cabin",
        ]
    )
    for row in _rows_for(job):
        if not row.get("issues"):
            continue
        inputs = row.get("inputs", {})
        for issue in row["issues"]:
            writer.writerow(
                [
                    row["row_number"],
                    row["source_row"],
                    STATUS_LABEL.get(row["status"], row["status"]),
                    guard_text(issue["code"]),
                    guard_text(issue.get("field") or ""),
                    guard_text(issue.get("message")),
                    guard_text(inputs.get("airline")),
                    guard_text(inputs.get("source_city")),
                    guard_text(inputs.get("destination_city")),
                    guard_text(inputs.get("cabin")),
                ]
            )
    return buffer.getvalue().encode("utf-8")


def _metadata_rows(job: BatchJob) -> list[tuple[str, Any]]:
    summary = job.validation_summary
    prediction = job.prediction or {}
    prediction_summary = prediction.get("summary", {})
    uploaded = job.uploaded_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    return [
        ("Report", "Batch airfare prediction results"),
        ("Generated at", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")),
        ("Job reference", job.job_id),
        ("Uploaded file", guard_text(job.filename)),
        ("Uploaded at", uploaded),
        ("File format", job.file_format.upper()),
        ("Worksheet", guard_text(job.sheet_name or "n/a")),
        ("Total data rows", summary.get("total_rows", 0)),
        ("Valid rows", summary.get("valid_rows", 0)),
        ("Rows with warnings", summary.get("warning_rows", 0)),
        ("Invalid rows", summary.get("invalid_rows", 0)),
        ("Blank rows skipped", summary.get("blank_rows", 0)),
        ("Rows predicted", prediction_summary.get("predicted_rows", 0)),
        ("Rows with prediction failure", prediction_summary.get("failed_rows", 0)),
        ("Model version", prediction.get("model_version") or "not run"),
        ("Processing status", "predictions generated" if prediction else "validated, not predicted"),
        ("Scientific limitation 1", "The training data has no booking timestamp or departure date."),
        ("Scientific limitation 2", "days_left is a booking-window feature, not a calendar date."),
        ("Scientific limitation 3", "No live prices, availability or airline inventory is used."),
        ("Scientific limitation 4", INTERVAL_NOTE),
        ("Disclaimer", DISCLAIMER),
    ]


def build_xlsx(job: BatchJob) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    evaluation = bool(job.prediction and job.prediction.get("evaluation_enabled"))
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Predictions"

    header_fill = PatternFill("solid", fgColor="1F3A5F")
    header_font = Font(color="FFFFFF", bold=True)
    header = _header(evaluation)
    sheet.append(header)
    for index in range(1, len(header) + 1):
        cell = sheet.cell(row=1, column=index)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center")

    money_columns = {
        index + 1
        for index, (name, kind) in enumerate(RESULT_COLUMNS)
        if kind == "money"
    }
    for row in _rows_for(job):
        sheet.append(result_values(job, row, evaluation))
        line = sheet.max_row
        for column in money_columns:
            sheet.cell(row=line, column=column).number_format = "#,##0.00"
        if row["status"] in {"invalid", "prediction_failed"}:
            for column in range(1, len(header) + 1):
                sheet.cell(row=line, column=column).fill = PatternFill("solid", fgColor="FDECEA")

    widths = {
        "A": 10, "B": 10, "C": 16, "D": 15, "E": 16, "F": 11, "G": 12, "H": 10,
        "I": 14, "J": 15, "K": 15, "L": 18, "M": 18, "N": 18, "O": 24, "P": 14,
        "Q": 46, "R": 46,
    }
    for column, width in widths.items():
        if column <= get_column_letter(len(header)):
            sheet.column_dimensions[column].width = width
    sheet.freeze_panes = "A2"

    issues_sheet = workbook.create_sheet("Invalid rows")
    issues_sheet.append(["row_number", "source_row", "status", "code", "field", "message"])
    for index in range(1, 7):
        cell = issues_sheet.cell(row=1, column=index)
        cell.fill = header_fill
        cell.font = header_font
    for row in _rows_for(job):
        for issue in row.get("issues", []):
            issues_sheet.append(
                [
                    row["row_number"],
                    row["source_row"],
                    STATUS_LABEL.get(row["status"], row["status"]),
                    guard_text(issue["code"]),
                    guard_text(issue.get("field") or ""),
                    guard_text(issue.get("message")),
                ]
            )
    for column, width in {"A": 12, "B": 12, "C": 28, "D": 24, "E": 14, "F": 70}.items():
        issues_sheet.column_dimensions[column].width = width

    meta = workbook.create_sheet("Metadata")
    meta.append(["Field", "Value"])
    for index in (1, 2):
        meta.cell(row=1, column=index).fill = header_fill
        meta.cell(row=1, column=index).font = header_font
    for label, value in _metadata_rows(job):
        meta.append([label, value])
    meta.column_dimensions["A"].width = 30
    meta.column_dimensions["B"].width = 100

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
