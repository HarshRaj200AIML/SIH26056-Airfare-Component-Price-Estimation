"""Orchestration for the Phase 18 batch dataset feature.

The service is deliberately a thin layer over the existing pieces:

* parsing (``batch_parsing``) reads bytes that are already in memory;
* mapping (``batch_columns``) only knows the predictor's documented inputs;
* validation (``batch_validation``) delegates every row to
  ``FarePredictor.validate_payload``, the same contract ``/predict`` uses;
* prediction goes through ``ModelService.predict``, so the batch path cannot drift from the live one.

Jobs are transient. They live in a bounded in-process store, never in the database, and the
consequences (restart clears them, one worker only) are reported to the client instead of hidden.
"""

from __future__ import annotations

import csv
import io
import math
import re
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from backend.app.core.config import Settings
from backend.app.core.exceptions import NotFoundError, UnsupportedRequestError
from backend.app.core.logging import get_logger
from backend.app.schemas.batch import (
    BatchActionRequest,
    BatchLimits,
    ColumnMappingEntry,
    DatasetInfo,
    DistributionBucket,
    ErrorsResponse,
    MappingReport,
    Pagination,
    PredictionSummary,
    ResultsResponse,
    RowIssue,
    RowResult,
    UploadResponse,
    ValidationSummary,
)
from backend.app.services.batch_columns import (
    ALL_INPUTS,
    MINUTE_COLUMNS,
    REQUIRED_FIELDS,
    apply_mapping_override,
    detect_mapping,
    normalise_header,
    template_header,
    template_rows,
)
from backend.app.services.batch_export import (
    DISCLAIMER,
    INTERVAL_NOTE,
    build_csv,
    build_error_csv,
    build_xlsx,
)
from backend.app.services.batch_parsing import ParsedDataset, parse_dataset
from backend.app.services.batch_store import BatchJob, BatchJobStore
from backend.app.services.batch_validation import (
    INVALID,
    WARNING,
    actual_fare_value,
    summarise,
    validate_dataset,
)
from backend.app.services.model_service import ModelService

log = get_logger("batch")

PROCESSING_TIME_LIMIT = "PROCESSING_TIME_LIMIT"

#: Sorting is an allowlist, never a string interpolated into anything.
SORTS: dict[str, Callable[[dict[str, Any]], Any]] = {
    "row_number": lambda row: row["row_number"],
    "source_row": lambda row: row["source_row"],
    "predicted_fare": lambda row: row.get("predicted_fare"),
    "status": lambda row: row["status"],
    "airline": lambda row: str(row.get("inputs", {}).get("airline", "")).lower(),
    "source_city": lambda row: str(row.get("inputs", {}).get("source_city", "")).lower(),
    "destination_city": lambda row: str(row.get("inputs", {}).get("destination_city", "")).lower(),
    "cabin": lambda row: str(row.get("inputs", {}).get("cabin", "")).lower(),
    "days_left": lambda row: _as_number(row.get("inputs", {}).get("days_left")),
    "duration": lambda row: _as_number((row.get("payload") or {}).get("duration")),
}

STATUS_ORDER = {"predicted": 0, "warning": 1, "valid": 2, "invalid": 3, "prediction_failed": 4}

ROW_FIELDS = (
    "row_number",
    "source_row",
    "status",
    "inputs",
    "issues",
    "warnings",
    "predicted_fare",
    "interval_lower",
    "interval_upper",
    "model_version",
    "actual_fare",
    "error_pct",
)


def _as_number(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float("-inf")


def _row_model(row: dict[str, Any]) -> RowResult:
    return RowResult(**{key: row.get(key) for key in ROW_FIELDS})


def _stamp(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


class BatchPredictionService:
    def __init__(
        self, settings: Settings, model: ModelService, store: BatchJobStore | None = None
    ) -> None:
        self.settings = settings
        self.model = model
        self.store = store or BatchJobStore(settings)

    # ------------------------------------------------------------------ limits
    def limits(self) -> BatchLimits:
        return BatchLimits(
            max_upload_bytes=self.settings.batch_max_upload_bytes,
            max_rows=self.settings.batch_max_rows,
            max_columns=self.settings.batch_max_columns,
            max_cell_chars=self.settings.batch_max_cell_chars,
            max_processing_seconds=self.settings.batch_max_processing_seconds,
            retention_minutes=self.settings.batch_retention_minutes,
            max_concurrent_jobs=self.settings.batch_max_jobs,
            supported_formats=[".csv", ".xlsx"],
        )

    def template_csv(self) -> bytes:
        """A template whose columns come from the real model schema, not from imagination."""
        predictor = self.model.ensure_ready()
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer, lineterminator="\r\n")
        writer.writerow(template_header())
        for row in template_rows(predictor):
            writer.writerow(row)
        return buffer.getvalue().encode("utf-8")

    # ------------------------------------------------------------------ upload
    def upload(
        self, filename: str, content: bytes, content_type: str | None, owner: str
    ) -> UploadResponse:
        predictor = self.model.ensure_ready()
        dataset = parse_dataset(filename, content, self.settings, content_type)
        mapping = detect_mapping(dataset.headers)
        rows = validate_dataset(
            dataset, mapping.mapping, mapping.conversions, predictor, self.settings
        )
        job = self.store.create(
            owner=owner,
            filename=dataset.filename,
            file_format=dataset.file_format,
            size_bytes=dataset.size_bytes,
            encoding=dataset.encoding,
            sheet_name=dataset.sheet_name,
            headers=list(dataset.headers),
            rows=list(dataset.rows),
            blank_rows=dataset.blank_rows,
            mapping_report=mapping.as_report(),
            conversions=list(mapping.conversions),
            validation=rows,
            validation_summary=summarise(rows, dataset.blank_rows),
            file_warnings=list(dataset.file_warnings),
        )
        log.info(
            "batch_upload job_id=%s format=%s rows=%s valid=%s invalid=%s",
            job.job_id[:8],
            job.file_format,
            job.validation_summary["total_rows"],
            job.validation_summary["valid_rows"] + job.validation_summary["warning_rows"],
            job.validation_summary["invalid_rows"],
        )
        return self._upload_response(job)

    def job_info(self, job_id: str, owner: str) -> DatasetInfo:
        job = self.store.get(job_id, owner)
        return self._dataset_info(job)

    def preview(self, job_id: str, owner: str) -> UploadResponse:
        return self._upload_response(self.store.get(job_id, owner))

    def revalidate(
        self, job_id: str, owner: str, payload: BatchActionRequest | None = None
    ) -> UploadResponse:
        job = self.store.get(job_id, owner)
        predictor = self.model.ensure_ready()
        dataset = self._dataset(job)
        mapping = detect_mapping(job.headers)
        if payload and payload.mapping:
            try:
                mapping = apply_mapping_override(job.headers, payload.mapping, mapping)
            except ValueError as exc:
                from backend.app.core.exceptions import UnsupportedRequestError

                raise UnsupportedRequestError(f"Invalid column mapping: {exc}") from exc

        rows = validate_dataset(
            dataset, mapping.mapping, mapping.conversions, predictor, self.settings
        )
        job.mapping_report = mapping.as_report()
        job.conversions = list(mapping.conversions)
        job.validation = rows
        job.validation_summary = summarise(rows, job.blank_rows)
        job.prediction = None
        log.info("batch_revalidated job_id=%s rows=%s", job.job_id[:8], len(rows))
        return self._upload_response(job)

    # ----------------------------------------------------------------- predict
    def predict(
        self, job_id: str, owner: str, payload: BatchActionRequest | None = None
    ) -> PredictionSummary:
        job = self.store.get(job_id, owner)
        payload = payload or BatchActionRequest()
        if payload.mapping:
            self.revalidate(job_id, owner, payload)
            job = self.store.get(job_id, owner)
        if job.prediction is not None:
            return self._summary(job, already_processed=True)

        predictor = self.model.ensure_ready()
        started = time.perf_counter()
        deadline = started + self.settings.batch_max_processing_seconds
        stopped_at_limit = False

        rows: list[dict[str, Any]] = []
        for row in job.validation:
            result = dict(row)
            if result["status"] == INVALID:
                rows.append(result)
                continue
            if time.perf_counter() > deadline:
                stopped_at_limit = True
                result["status"] = "prediction_failed"
                result["issues"] = [
                    {
                        "code": PROCESSING_TIME_LIMIT,
                        "field": None,
                        "message": (
                            "Prediction stopped at the configured processing time limit of "
                            f"{self.settings.batch_max_processing_seconds} seconds. Increase "
                            "BATCH_MAX_PROCESSING_SECONDS or split the file."
                        ),
                    }
                ]
                rows.append(result)
                continue
            try:
                predicted = predictor.predict(dict(result["payload"]))
            except Exception as exc:  # a single bad row must not lose the whole file
                code = getattr(exc, "code", "PREDICTION_FAILED")
                message = str(getattr(exc, "message", None) or exc)
                result["status"] = "prediction_failed"
                result["issues"] = [
                    {"code": str(code), "field": None, "message": message}
                ]
            else:
                result["status"] = "predicted"
                result["predicted_fare"] = float(predicted["predicted_fare"])
                result["interval_lower"] = predicted.get("interval_lower")
                result["interval_upper"] = predicted.get("interval_upper")
                result["model_version"] = predicted.get("model_version")
                result["warnings"] = result["warnings"] + [
                    _predictor_warning(text)
                    for text in predicted.get("warnings", [])
                    if text not in job.mapping_report.get("warnings", [])
                ]
            rows.append(result)

        evaluation = self._apply_evaluation(job, rows, payload.include_actual_fare_evaluation)
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        model_version = predictor.metadata.get("model_version", "unknown")
        summary = self._prediction_summary(
            job,
            rows,
            duration_ms=duration_ms,
            model_version=model_version,
            stopped_at_limit=stopped_at_limit,
            evaluation_enabled=evaluation,
        )
        job.prediction = {
            "rows": rows,
            "summary": summary.model_dump(),
            "model_version": model_version,
            "generated_at": _stamp(datetime.now(UTC)),
            "evaluation_enabled": evaluation,
        }
        log.info(
            "batch_predicted job_id=%s rows=%s predicted=%s failed=%s duration_ms=%s",
            job.job_id[:8],
            summary.rows_total,
            summary.predicted_rows,
            summary.failed_rows,
            duration_ms,
        )
        return summary

    # ----------------------------------------------------------------- results
    def results(
        self,
        job_id: str,
        owner: str,
        *,
        limit: int,
        offset: int,
        query: str | None,
        sort: str,
        order: str,
    ) -> ResultsResponse:
        job = self.store.get(job_id, owner)
        rows = self._result_rows(job)
        if query:
            needle = query.strip().lower()
            rows = [row for row in rows if needle in self._search_text(row)]
        if sort not in SORTS:
            from backend.app.core.exceptions import UnsupportedRequestError

            raise UnsupportedRequestError(
                f"Unsupported sort field {sort!r}. Allowed: {', '.join(sorted(SORTS))}."
            )
        key = SORTS[sort]
        if sort == "status":
            # Equal statuses keep file order in both directions; only the group is reversed.
            rows = sorted(
                rows, key=lambda row: STATUS_ORDER.get(row["status"], 9), reverse=order == "desc"
            )
        else:
            # Rows without a value (an invalid row has no fare) sort last either way.
            present = [row for row in rows if key(row) is not None]
            missing = [row for row in rows if key(row) is None]
            rows = sorted(present, key=key, reverse=order == "desc") + missing
        total = len(rows)
        window = rows[offset : offset + limit]
        evaluation = bool(job.prediction and job.prediction.get("evaluation_enabled"))
        return ResultsResponse(
            job_id=job.job_id,
            status="predicted" if job.prediction else "awaiting_prediction",
            generated_at=(
                job.prediction["generated_at"]
                if job.prediction
                else _stamp(job.uploaded_at)
            ),
            model_version=(
                job.prediction["model_version"] if job.prediction else None
            ),
            disclaimer=DISCLAIMER,
            interval_note=INTERVAL_NOTE,
            validation=ValidationSummary(**job.validation_summary),
            summary=(
                PredictionSummary(**job.prediction["summary"]) if job.prediction else None
            ),
            pagination=Pagination(
                total=total, limit=limit, offset=offset, query=query, sort=sort, order=order
            ),
            items=[_row_model(row) for row in window],
            evaluation_enabled=evaluation,
        )

    def errors(
        self, job_id: str, owner: str, *, limit: int, offset: int
    ) -> ErrorsResponse:
        job = self.store.get(job_id, owner)
        rows = self._result_rows(job)
        problem_rows = [row for row in rows if row.get("issues")]
        counted = summarise(rows, job.blank_rows)["error_counts"]
        window = problem_rows[offset : offset + limit]
        failed = sum(1 for row in rows if row["status"] == "prediction_failed")
        return ErrorsResponse(
            job_id=job.job_id,
            total_rows=len(rows),
            invalid_rows=sum(1 for row in rows if row["status"] == INVALID),
            failed_prediction_rows=failed,
            error_counts=counted,
            rows=[_row_model(row) for row in window],
            truncated=offset + len(window) < len(problem_rows),
            file_warnings=list(job.file_warnings),
            message=(
                "Every row is kept in file order: invalid rows are reported here, never silently "
                "dropped, and rows that could not be predicted carry their reason."
            ),
        )

    def delete(self, job_id: str, owner: str) -> None:
        self.store.delete(job_id, owner)

    # ------------------------------------------------------------ explanations
    def explanation_rows(
        self, job_id: str, owner: str, row_numbers: list[int]
    ) -> list[dict[str, Any]]:
        """Selected, already-validated payloads for the Phase 19 explanation endpoint.

        Explanations are computed only when this method is called, so a normal batch prediction
        pays no SHAP cost. Order is exactly the caller's order, and a row that cannot be explained
        is returned with a reason instead of being dropped.
        """
        job = self.store.get(job_id, owner)
        if job.prediction is None:
            raise UnsupportedRequestError(
                "Generate batch predictions before requesting explanations for their rows."
            )
        by_number = {int(row["row_number"]): row for row in job.prediction["rows"]}
        selected: list[dict[str, Any]] = []
        for number in row_numbers:
            row = by_number.get(number)
            if row is None:
                selected.append(
                    {
                        "row_number": number,
                        "payload": None,
                        "error_code": "ROW_NOT_FOUND",
                        "error_message": f"Row {number} does not exist in this job.",
                    }
                )
                continue
            if row["status"] != "predicted":
                selected.append(
                    {
                        "row_number": number,
                        "payload": None,
                        "error_code": "ROW_NOT_EXPLAINABLE",
                        "error_message": (
                            f"Row {number} has status {row['status']!r} and no prediction to "
                            "explain."
                        ),
                    }
                )
                continue
            payload = row.get("payload") or {}
            selected.append(
                {
                    "row_number": number,
                    "payload": dict(payload),
                    "error_code": None,
                    "error_message": None,
                }
            )
        return selected

    # ------------------------------------------------------------------ export
    def export(self, job_id: str, owner: str, file_format: str) -> tuple[bytes, str, str]:
        job = self.store.get(job_id, owner)
        stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(job.filename).stem).strip("._") or "batch"
        if file_format == "xlsx":
            payload = build_xlsx(job)
            return (
                payload,
                f"{stem}_predictions.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        if file_format == "errors":
            return (
                build_error_csv(job),
                f"{stem}_invalid_rows.csv",
                "text/csv; charset=utf-8",
            )
        return build_csv(job), f"{stem}_predictions.csv", "text/csv; charset=utf-8"

    # ----------------------------------------------------------------- helpers
    def _dataset(self, job: BatchJob) -> ParsedDataset:
        return ParsedDataset(
            filename=job.filename,
            file_format=job.file_format,
            size_bytes=job.size_bytes,
            encoding=job.encoding,
            sheet_name=job.sheet_name,
            headers=list(job.headers),
            rows=list(job.rows),
            blank_rows=job.blank_rows,
            file_warnings=list(job.file_warnings),
        )

    def _dataset_info(self, job: BatchJob) -> DatasetInfo:
        return DatasetInfo(
            job_id=job.job_id,
            status="predicted" if job.prediction else "awaiting_prediction",
            filename=job.filename,
            size_bytes=job.size_bytes,
            file_format=job.file_format,
            encoding=job.encoding,
            sheet_name=job.sheet_name,
            uploaded_at=_stamp(job.uploaded_at),
            expires_at=_stamp(job.expires_at),
            model_version=(
                job.prediction["model_version"]
                if job.prediction
                else self._model_version()
            ),
        )

    def _model_version(self) -> str | None:
        try:
            return self.model.ensure_ready().metadata.get("model_version")
        except Exception:  # the upload endpoint already fails loudly when the model is down
            return None

    def _upload_response(self, job: BatchJob) -> UploadResponse:
        mapping_report = MappingReport(**job.mapping_report)
        preview = [
            {header: row[index] for index, header in enumerate(job.headers)}
            for row in job.rows[: self.settings.batch_preview_rows]
        ]
        problems = [row for row in job.validation if row["issues"] or row["warnings"]]
        capped = problems[: self.settings.batch_max_errors_returned]
        return UploadResponse(
            **self._dataset_info(job).model_dump(),
            limits=self.limits(),
            columns=list(job.headers),
            mapping=mapping_report,
            mapping_entries=self._mapping_entries(job),
            preview=preview,
            preview_truncated=len(job.rows) > len(preview),
            validation=ValidationSummary(**job.validation_summary),
            issues=[
                _row_model(row).model_copy(
                    update={"issues": [RowIssue(**item) for item in row["issues"]]}
                )
                for row in capped
            ],
            issues_truncated=len(problems) > len(capped),
            file_warnings=list(job.file_warnings),
            disclaimer=DISCLAIMER,
            retention_note=(
                f"This job is held in memory for {self.settings.batch_retention_minutes} minutes and "
                "is never written to the database. A server restart removes it."
            ),
        )

    def _mapping_entries(self, job: BatchJob) -> list[ColumnMappingEntry]:
        mapping = job.mapping_report.get("mapping", {})
        entries: list[ColumnMappingEntry] = []
        for field_name in ALL_INPUTS:
            column = mapping.get(field_name)
            required = field_name in REQUIRED_FIELDS
            note = None
            if not column:
                note = (
                    "Required column not found — every row will be reported invalid."
                    if required
                    else "Optional: the model default is used when absent."
                )
            elif normalise_header(column) in MINUTE_COLUMNS:
                note = "Read as minutes and converted to hours for the model."
            entries.append(
                ColumnMappingEntry(
                    input_field=field_name,
                    column=column,
                    required=required,
                    matched=bool(column),
                    note=note,
                )
            )
        return entries

    def _result_rows(self, job: BatchJob) -> list[dict[str, Any]]:
        return list(job.prediction["rows"]) if job.prediction else list(job.validation)

    @staticmethod
    def _search_text(row: dict[str, Any]) -> str:
        parts = [str(row["row_number"]), str(row["source_row"]), row["status"]]
        parts.extend(str(value) for value in row.get("inputs", {}).values())
        return " ".join(parts).lower()

    def _apply_evaluation(
        self, job: BatchJob, rows: list[dict[str, Any]], requested: bool
    ) -> bool:
        """Optional accuracy check against an observed fare column, never a model feature."""
        column = job.mapping_report.get("actual_fare_column")
        if not requested or not column or column not in job.headers:
            return False
        index = job.headers.index(column)
        for row in rows:
            if row["status"] != "predicted":
                continue
            source_index = row["row_number"] - 1
            if not 0 <= source_index < len(job.rows):
                continue
            actual = actual_fare_value(job.rows[source_index][index])
            if actual is None:
                continue
            row["actual_fare"] = actual
            if row.get("predicted_fare") is not None:
                row["error_pct"] = round(
                    (float(row["predicted_fare"]) - actual) / actual * 100, 2
                )
        return True

    def _prediction_summary(
        self,
        job: BatchJob,
        rows: list[dict[str, Any]],
        *,
        duration_ms: float,
        model_version: str,
        stopped_at_limit: bool,
        evaluation_enabled: bool,
    ) -> PredictionSummary:
        fares = [
            float(row["predicted_fare"])
            for row in rows
            if row["status"] == "predicted" and row.get("predicted_fare") is not None
        ]
        widths = [
            float(row["interval_upper"]) - float(row["interval_lower"])
            for row in rows
            if row["status"] == "predicted"
            and row.get("interval_upper") is not None
            and row.get("interval_lower") is not None
        ]
        return PredictionSummary(
            rows_total=len(rows),
            valid_rows=sum(1 for row in rows if row["status"] in {"predicted", WARNING}),
            invalid_rows=sum(1 for row in rows if row["status"] == INVALID),
            predicted_rows=len(fares),
            failed_rows=sum(1 for row in rows if row["status"] == "prediction_failed"),
            duration_ms=duration_ms,
            model_version=model_version,
            mean_fare=round(sum(fares) / len(fares), 2) if fares else None,
            min_fare=round(min(fares), 2) if fares else None,
            max_fare=round(max(fares), 2) if fares else None,
            mean_interval_width=round(sum(widths) / len(widths), 2) if widths else None,
            distribution=self._distribution(fares),
            stopped_at_time_limit=stopped_at_limit,
            max_processing_seconds=self.settings.batch_max_processing_seconds,
            already_processed=False,
            evaluation_enabled=evaluation_enabled,
        )

    def _summary(self, job: BatchJob, *, already_processed: bool) -> PredictionSummary:
        if job.prediction is None:  # pragma: no cover - both callers check this first
            raise NotFoundError("This batch job has not been predicted yet.")
        summary = dict(job.prediction["summary"])
        summary["already_processed"] = already_processed
        return PredictionSummary(**summary)

    @staticmethod
    def _distribution(fares: list[float]) -> list[DistributionBucket]:
        """Eight real-data buckets; empty when nothing was predicted (never a fake chart)."""
        if not fares:
            return []
        low, high = min(fares), max(fares)
        if math.isclose(low, high):
            pad = max(low * 0.05, 1.0)
            low, high = low - pad, high + pad
        width = (high - low) / 8
        counts = [0] * 8
        for fare in fares:
            index = min(int((fare - low) / width), 7)
            counts[index] += 1
        return [
            DistributionBucket(
                label=f"₹{low + index * width:,.0f}–₹{low + (index + 1) * width:,.0f}",
                lower=round(low + index * width, 2),
                upper=round(low + (index + 1) * width, 2),
                count=counts[index],
            )
            for index in range(8)
        ]


def _predictor_warning(text: str) -> str:
    """Keep a predictor warning readable without inventing a code that is not there."""
    if text.startswith(("DEPARTURE_SLOT_DEFAULTED", "ARRIVAL_SLOT_DEFAULTED")):
        code, _, detail = text.partition(" ")
        label = (
            "Departure time slot defaulted"
            if code.startswith("DEPARTURE")
            else "Arrival time slot defaulted"
        )
        return f"{label}{(' to ' + detail.strip()) if detail.strip() else ''}."
    return text.replace("_", " ").capitalize()


__all__ = ["PROCESSING_TIME_LIMIT", "SORTS", "BatchPredictionService"]
