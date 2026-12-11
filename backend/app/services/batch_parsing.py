"""Safe parsing of an uploaded CSV or XLSX into headers and raw rows.

Design decisions that matter for security:

* the bytes never touch the filesystem — they are decoded from memory, so there is no temporary file
  to leak, traverse or forget to delete;
* the extension is checked, then the *content* is checked (UTF-8/UTF-16 or a ZIP container), because
  a filename and a MIME type are both client-controlled;
* limits are enforced while reading, so a 40 MB file is rejected before it becomes 500k rows of
  Python objects.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

from backend.app.core.config import Settings
from backend.app.core.exceptions import AppError
from backend.app.core.logging import get_logger
from backend.app.services.batch_columns import normalise_header

log = get_logger("batch")

SUPPORTED_EXTENSIONS: dict[str, str] = {".csv": "csv", ".xlsx": "xlsx"}
REJECTED_EXTENSIONS: dict[str, str] = {
    ".xls": "Legacy .xls workbooks are not supported. Save the file as .xlsx and upload again.",
    ".xlsm": "Macro-enabled workbooks (.xlsm) are not accepted. Save as .xlsx without macros.",
    ".xlsb": "Binary workbooks (.xlsb) are not accepted. Save as .xlsx and upload again.",
}

ALLOWED_MIME_TYPES: dict[str, tuple[str, ...]] = {
    "csv": ("text/csv", "application/csv", "text/plain", "application/vnd.ms-excel", ""),
    "xlsx": (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/octet-stream",
        "application/zip",
        "",
    ),
}


class BatchFileError(AppError):
    """A rejected upload. The code is stable and safe to show to the user."""

    status_code = 422
    code = "INVALID_FILE"
    message = "The uploaded file could not be processed."

    def __init__(
        self,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
        status_code: int = 422,
    ):
        super().__init__(message, details)
        self.code = code
        self.status_code = status_code


@dataclass
class ParsedDataset:
    filename: str
    file_format: str
    size_bytes: int
    encoding: str | None
    sheet_name: str | None
    headers: list[str]
    rows: list[list[str]]
    blank_rows: int = 0
    file_warnings: list[str] = field(default_factory=list)


def _decode_text(content: bytes) -> tuple[str, str]:
    if content[:2] in (b"\xff\xfe", b"\xfe\xff"):
        try:
            return content.decode("utf-16"), "utf-16"
        except UnicodeDecodeError as exc:
            raise BatchFileError(
                "UNSUPPORTED_ENCODING", "The file declares UTF-16 but is not valid UTF-16."
            ) from exc
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return content.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    raise BatchFileError(
        "UNSUPPORTED_ENCODING",
        "The file is not valid UTF-8 text. Save it as UTF-8 CSV and upload again.",
    )


def _sniff_delimiter(sample: str) -> str:
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        # One column is still a valid (if useless) CSV; the header check reports the real problem.
        return ","


def _check_header_row(headers: list[str], limits: Settings) -> list[str]:
    """Validate the header row, naming a leading unnamed column instead of rejecting the file.

    Spreadsheet and pandas exports write the row index into an unnamed first column. That column is
    never a model input, so a whole otherwise-valid file is not refused for it; a blank header in any
    other position still fails, because that is a genuinely unnamed data column.
    """
    if not headers or all(not str(header).strip() for header in headers):
        raise BatchFileError(
            "MISSING_HEADERS",
            "The first row is empty: the file must start with a header row naming the columns.",
        )
    notes: list[str] = []
    if not str(headers[0]).strip():
        headers[0] = "Unnamed: 1"
        notes.append(
            "Column 1 had no header, so it was kept as 'Unnamed: 1' and is not used as a model "
            "input."
        )
    blank = [index + 1 for index, header in enumerate(headers) if not str(header).strip()]
    if blank:
        raise BatchFileError(
            "MISSING_HEADERS",
            f"Column {blank[0]} has no header. Every column must be named in the first row.",
            {"columns": blank},
        )
    if len(headers) > limits.batch_max_columns:
        raise BatchFileError(
            "TOO_MANY_COLUMNS",
            f"The file has {len(headers)} columns; the limit is {limits.batch_max_columns}.",
            {"columns": len(headers), "limit": limits.batch_max_columns},
        )
    counts: dict[str, list[str]] = {}
    for header in headers:
        counts.setdefault(normalise_header(header), []).append(header)
    duplicates = [names for names in counts.values() if len(names) > 1]
    if duplicates:
        raise BatchFileError(
            "DUPLICATE_HEADERS",
            "Duplicate column headers: " + ", ".join(", ".join(names) for names in duplicates),
            {"duplicates": duplicates},
        )
    return notes


def _check_cell(value: str, row_number: int, column: str, limits: Settings) -> str:
    text = "" if value is None else value
    if len(text) > limits.batch_max_cell_chars:
        raise BatchFileError(
            "CELL_TOO_LONG",
            f"Row {row_number}, column {column!r} has {len(text)} characters; the limit is "
            f"{limits.batch_max_cell_chars}.",
            {"row": row_number, "column": column, "limit": limits.batch_max_cell_chars},
        )
    return text


def _check_row_limits(row_count: int, limits: Settings) -> None:
    if row_count > limits.batch_max_rows:
        raise BatchFileError(
            "TOO_MANY_ROWS",
            f"The file has more than {limits.batch_max_rows} data rows, which is the supported "
            "maximum for one upload. Split the file and upload the parts separately.",
            {"limit": limits.batch_max_rows},
        )


def _parse_csv(content: bytes, filename: str, limits: Settings) -> ParsedDataset:
    if b"\x00" in content:
        raise BatchFileError(
            "CORRUPT_FILE", "The file contains binary data, so it is not a text CSV."
        )
    text, encoding = _decode_text(content)
    first_line = text.splitlines()[0] if text.splitlines() else ""
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=_sniff_delimiter(first_line))
    try:
        records = list(reader)
    except csv.Error as exc:
        raise BatchFileError(
            "MALFORMED_CSV", f"The CSV could not be parsed: {exc}."
        ) from exc

    if not records:
        raise BatchFileError("EMPTY_FILE", "The file is empty.")

    headers = [str(value) for value in records[0]]
    header_notes = _check_header_row(headers, limits)

    rows: list[list[str]] = []
    blank_rows = 0
    for offset, record in enumerate(records[1:], start=1):
        if all(not str(value).strip() for value in record):
            blank_rows += 1
            continue
        if len(record) > len(headers) and any(str(value).strip() for value in record[len(headers):]):
            raise BatchFileError(
                "MALFORMED_ROW",
                f"Row {offset + 1} has {len(record)} fields but the header has {len(headers)}.",
                {"row": offset + 1, "fields": len(record), "columns": len(headers)},
            )
        padded = [str(value) for value in record[: len(headers)]]
        padded += [""] * (len(headers) - len(padded))
        rows.append(
            [
                _check_cell(value, offset + 1, headers[index], limits)
                for index, value in enumerate(padded)
            ]
        )
        _check_row_limits(len(rows), limits)

    if not rows:
        raise BatchFileError(
            "NO_DATA_ROWS", "The file has a header row but no data rows to predict."
        )

    return ParsedDataset(
        filename=filename,
        file_format="csv",
        size_bytes=len(content),
        encoding=encoding,
        sheet_name=None,
        headers=headers,
        rows=rows,
        blank_rows=blank_rows,
        file_warnings=header_notes,
    )


def _cell_to_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else repr(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def _parse_xlsx(content: bytes, filename: str, limits: Settings) -> ParsedDataset:
    if not content.startswith(b"PK\x03\x04"):
        raise BatchFileError(
            "CORRUPT_FILE",
            "The file is not a valid .xlsx workbook. Re-export it as .xlsx and upload again.",
        )
    from openpyxl import load_workbook

    try:
        workbook = load_workbook(
            io.BytesIO(content), read_only=True, data_only=True, keep_links=False
        )
    except Exception as exc:  # zip bomb, truncated archive, bad XML, unsupported container
        log.warning("xlsx_open_failed error=%s", type(exc).__name__)
        raise BatchFileError(
            "CORRUPT_FILE", "The workbook could not be opened; it may be corrupt or incomplete."
        ) from exc

    try:
        if not workbook.worksheets:
            raise BatchFileError("INVALID_WORKSHEET", "The workbook contains no worksheet.")
        sheet = workbook.worksheets[0]
        if (sheet.max_row or 0) < 2:
            raise BatchFileError(
                "EMPTY_FILE", f"Worksheet {sheet.title!r} has no data rows."
            )
        if (sheet.max_column or 0) > limits.batch_max_columns:
            raise BatchFileError(
                "TOO_MANY_COLUMNS",
                f"Worksheet {sheet.title!r} has {sheet.max_column} columns; the limit is "
                f"{limits.batch_max_columns}.",
                {"columns": sheet.max_column, "limit": limits.batch_max_columns},
            )

        headers: list[str] | None = None
        header_notes: list[str] = []
        rows: list[list[str]] = []
        blank_rows = 0
        for index, record in enumerate(sheet.iter_rows(values_only=True), start=1):
            values = [_cell_to_text(value) for value in record]
            if headers is None:
                headers = values
                header_notes = _check_header_row(headers, limits)
                continue
            if not any(value.strip() for value in values):
                blank_rows += 1
                continue
            padded = values[: len(headers)] + [""] * max(0, len(headers) - len(values))
            rows.append(
                [
                    _check_cell(value, index, headers[column], limits)
                    for column, value in enumerate(padded)
                ]
            )
            _check_row_limits(len(rows), limits)
    finally:
        workbook.close()

    if not headers:
        raise BatchFileError("MISSING_HEADERS", "The worksheet has no header row.")
    if not rows:
        raise BatchFileError(
            "NO_DATA_ROWS", "The worksheet has a header row but no data rows to predict."
        )

    return ParsedDataset(
        filename=filename,
        file_format="xlsx",
        size_bytes=len(content),
        encoding=None,
        sheet_name=sheet.title,
        headers=headers,
        rows=rows,
        blank_rows=blank_rows,
        file_warnings=header_notes,
    )


def parse_dataset(
    filename: str,
    content: bytes,
    settings: Settings,
    content_type: str | None = None,
) -> ParsedDataset:
    """Validate the upload at the container level, then parse it into headers and rows."""
    if not content:
        raise BatchFileError("EMPTY_FILE", "The uploaded file is empty.")

    if len(content) > settings.batch_max_upload_bytes:
        raise BatchFileError(
            "FILE_TOO_LARGE",
            f"The file is {len(content):,} bytes; the limit is "
            f"{settings.batch_max_upload_bytes:,} bytes.",
            {"size_bytes": len(content), "limit_bytes": settings.batch_max_upload_bytes},
            status_code=413,
        )

    # Never trust the client-supplied name beyond its extension.
    safe_name = Path(filename or "").name
    extension = Path(safe_name).suffix.lower()
    if not extension:
        raise BatchFileError(
            "UNSUPPORTED_FILE_TYPE",
            "The file has no extension. Supported formats are .csv and .xlsx.",
            {"supported": [".csv", ".xlsx"]},
        )
    if extension in REJECTED_EXTENSIONS:
        raise BatchFileError(
            "UNSUPPORTED_FILE_TYPE", REJECTED_EXTENSIONS[extension], {"extension": extension}
        )
    if extension not in SUPPORTED_EXTENSIONS:
        raise BatchFileError(
            "UNSUPPORTED_FILE_TYPE",
            f"{extension} files are not supported. Upload a .csv or .xlsx file.",
            {"extension": extension, "supported": [".csv", ".xlsx"]},
        )

    file_format = SUPPORTED_EXTENSIONS[extension]
    warnings: list[str] = []

    declared = (content_type or "").split(";")[0].strip().lower()
    if declared and declared not in ALLOWED_MIME_TYPES[file_format]:
        warnings.append(
            f"The browser declared {declared!r} for a {extension} file; the content was checked "
            "instead of the declared type."
        )

    if file_format == "csv":
        dataset = _parse_csv(content, safe_name, settings)
    else:
        dataset = _parse_xlsx(content, safe_name, settings)

    dataset.file_warnings.extend(warnings)
    log.info(
        "batch_dataset_parsed format=%s rows=%s columns=%s size_bytes=%s",
        dataset.file_format,
        len(dataset.rows),
        len(dataset.headers),
        dataset.size_bytes,
    )
    return dataset
