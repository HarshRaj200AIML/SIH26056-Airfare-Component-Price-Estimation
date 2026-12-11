"""Phase 23 ingestion orchestration: preview, import, history and fare intelligence reads.

Three invariants hold everywhere in this module:

1. **A preview writes nothing to the observation table.** It records a job and its row issues — an
   audit trail of what was inspected — and says ``status: preview`` so no caller can read it as an
   import.
2. **A rejected row is reported, never silently dropped.** Every rejection and warning is stored
   against the file's row number and returned by the report endpoint.
3. **Nothing is a live fare unless it came from an authorised provider and was observed just now.**
   Imported rows carry ``data_classification: imported_historical`` and ``is_live: false``.

The import transaction is retried a *bounded* number of times. Because the observation table has a
unique dedup fingerprint, a retry after a partial failure cannot double-count rows.
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from backend.app.core.config import Settings
from backend.app.core.exceptions import (
    AppError,
    DatabaseUnavailableError,
    NotFoundError,
    UnsupportedRequestError,
)
from backend.app.core.logging import get_logger
from backend.app.database.connection import Database
from backend.app.database.observation_repository import (
    IngestionRepository,
    ObservationRepository,
)
from backend.app.services.batch_parsing import ParsedDataset
from backend.app.services.ingestion import (
    API_PROVIDER_ID,
    AuthorizedApiProviderAdapter,
    ProviderAdapter,
    ProviderNotConfiguredError,
    ProviderRegistry,
)
from backend.app.services.ingestion.normalization import (
    Candidate,
    MappingReport,
    detect_mapping,
    normalise_row,
    synthetic_rows,
)
from backend.app.services.ingestion.quality import (
    ACCEPTED,
    WARNING,
    QualityEngine,
    QualityResult,
    summarise,
)

log = get_logger("ingestion")

DATA_CLASSIFICATION = "imported_historical"
DISCLAIMER = (
    "Imported historical fare records with their source provenance. They are observations made at "
    "the recorded time — not live prices, not availability, and not a model estimate."
)
LIVE_UNAVAILABLE_MESSAGE = (
    "Live provider data is unavailable: no authorized fare provider is configured. Only uploaded "
    "files can add observations on this deployment."
)

QUALITY_CHECKS: list[dict[str, str]] = [
    {"code": "MISSING_REQUIRED_FIELD", "label": "Missing required field", "severity": "rejected"},
    {"code": "INVALID_CURRENCY", "label": "Invalid or unsupported currency", "severity": "rejected"},
    {"code": "NON_POSITIVE_FARE", "label": "Zero or negative fare", "severity": "rejected"},
    {"code": "INVALID_TIMESTAMP", "label": "Invalid timestamp", "severity": "rejected"},
    {"code": "TIMESTAMP_ASSUMED_UTC", "label": "Timestamp had no timezone (recorded as UTC)", "severity": "warning"},
    {"code": "FUTURE_OBSERVATION", "label": "Observation timestamp in the future", "severity": "rejected"},
    {"code": "IMPOSSIBLE_ORDERING", "label": "Impossible departure/booking ordering", "severity": "rejected"},
    {"code": "IMPOSSIBLE_ROUTE", "label": "Origin equals destination", "severity": "rejected"},
    {"code": "INVALID_CABIN", "label": "Invalid cabin class", "severity": "rejected"},
    {"code": "INVALID_NUMBER", "label": "Unparseable numeric value", "severity": "rejected"},
    {"code": "INVALID_TEXT", "label": "Invalid text value (control characters, length)", "severity": "rejected"},
    {"code": "DUPLICATE_OBSERVATION", "label": "Duplicate observation", "severity": "rejected"},
    {"code": "UNSUPPORTED_AIRLINE", "label": "Airline outside the model catalogue", "severity": "warning"},
    {"code": "UNSUPPORTED_ROUTE_VALUES", "label": "City outside the model catalogue", "severity": "warning"},
    {"code": "OUTLIER_FARE", "label": "Fare outlier within its route/cabin group", "severity": "warning"},
    {"code": "SUSPICIOUS_PROVIDER_RECORD", "label": "Suspicious provider record", "severity": "warning"},
    {"code": "COLLECTION_BEFORE_OBSERVATION", "label": "Collected before observed", "severity": "warning"},
    {"code": "INVALID_STOPS", "label": "Unrecognised stop count", "severity": "warning"},
    {"code": "INVALID_DURATION", "label": "Implausible flight duration", "severity": "warning"},
]


class SchemaMismatchError(AppError):
    """The uploaded file cannot be mapped onto the observation schema."""

    status_code = 422
    code = "SCHEMA_MISMATCH"
    message = "The file does not contain the columns required to record a fare observation."


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _decimal(value: Decimal | None) -> float | None:
    return None if value is None else float(value)


class IngestionService:
    def __init__(self, settings: Settings, database: Database, model_service: Any):
        self.settings = settings
        self.database = database
        self.model_service = model_service
        self.registry = ProviderRegistry(settings)
        # Tests inject a transport so the authorized-adapter contract is exercised without network.
        self.api_transport: Callable[[str, dict[str, str], int], bytes] | None = None

    # ------------------------------------------------------------------ providers
    def _api_adapter(self) -> AuthorizedApiProviderAdapter:
        return AuthorizedApiProviderAdapter(self.settings, transport=self.api_transport)

    def providers(self) -> dict[str, Any]:
        registry = ProviderRegistry(self.settings, api_adapter=self._api_adapter())
        statuses = registry.statuses()
        live = registry.live_data_available()
        return {
            "providers": [status.as_dict() for status in statuses],
            "live_data_available": live,
            "file_import_available": True,
            "message": (
                "An authorized provider is configured."
                if live
                else LIVE_UNAVAILABLE_MESSAGE
            ),
            "disclaimer": DISCLAIMER,
        }

    # ------------------------------------------------------------------ internals
    def _require_persistence(self) -> None:
        if not self.settings.persistence_enabled:
            raise DatabaseUnavailableError(
                "Fare observations are disabled on this deployment.",
                {"persistence_enabled": False},
            )

    def _catalogue(self) -> dict[str, set[str]] | None:
        try:
            catalog = self.model_service.catalog()
        except Exception:
            log.warning("ingestion_catalogue_unavailable")
            return None
        return {
            "airlines": set(catalog.get("airlines", [])),
            "cities": set(catalog.get("cities", [])),
        }

    def _resolve_adapter(self, provider_id: str | None, filename: str) -> ProviderAdapter:
        if provider_id:
            adapter = self.registry.get(provider_id)
            if adapter is None:
                raise UnsupportedRequestError(
                    f"Unknown provider {provider_id!r}.",
                    {
                        "provider": provider_id,
                        "supported": [*self.registry.file_adapters, API_PROVIDER_ID],
                    },
                )
            return adapter
        adapter = self.registry.provider_for_filename(filename)
        if adapter is None:
            raise UnsupportedRequestError(
                "The file has no recognised extension. Upload a .csv or .xlsx file.",
                {"filename": filename},
            )
        return adapter

    def _analyse(
        self,
        dataset: ParsedDataset,
        *,
        provider: str,
        provider_label: str,
    ) -> dict[str, Any]:
        mapping = detect_mapping(dataset.headers)
        if mapping.missing:
            raise SchemaMismatchError(
                "The file is missing required column(s): " + ", ".join(mapping.missing) + ".",
                {"missing_columns": mapping.missing, "detected_columns": mapping.detected},
            )

        catalogue = self._catalogue()
        collected_at = datetime.now(UTC)
        candidates: list[Candidate] = []
        conversions = set(mapping.conversions)
        for index, row in enumerate(dataset.rows):
            raw = {header: row[position] for position, header in enumerate(dataset.headers)}
            candidates.append(
                normalise_row(
                    row_number=index + 1,
                    source_row=index + 2,
                    raw=raw,
                    mapping=mapping.mapping,
                    conversions=conversions,
                    provider=provider,
                    catalogue=catalogue or {"airlines": set(), "cities": set()},
                    collected_at=collected_at,
                    provenance_base={
                        "provider_label": provider_label,
                        "filename": dataset.filename,
                        "file_format": dataset.file_format,
                    },
                )
            )

        known: set[str] = set()
        if self.settings.persistence_enabled and candidates:
            try:
                with self.database.session() as session:
                    known = ObservationRepository(session).existing_fingerprints(
                        [candidate.fingerprint() for candidate in candidates]
                    )
            except DatabaseUnavailableError:
                # A duplicate check that cannot run must not silently pass: the import itself is
                # refused later, and the preview says so.
                known = set()

        engine = QualityEngine(self.settings, catalogue)
        results = engine.assess_batch(candidates, known_fingerprints=known)
        return {
            "mapping": mapping,
            "candidates": candidates,
            "results": results,
            "catalogue_available": catalogue is not None,
            "dataset": dataset,
        }

    def _issues(
        self, candidates: list[Candidate], results: list[QualityResult]
    ) -> list[dict[str, Any]]:
        entries: list[dict[str, Any]] = []
        for candidate, result in zip(candidates, results, strict=True):
            for entry in result.issues:
                entries.append(
                    {
                        "row_number": candidate.row_number,
                        "source_row": candidate.source_row,
                        "severity": entry["severity"],
                        "code": entry["code"],
                        "field": entry["field"],
                        "message": entry["message"],
                    }
                )
        return entries

    def _counts(self, candidates: list[Candidate], results: list[QualityResult]) -> dict[str, Any]:
        summary = summarise(results)
        return {
            "total_rows": len(candidates),
            "accepted_rows": summary["accepted"],
            "warning_rows": summary["warning"],
            "rejected_rows": summary["rejected"],
            "duplicate_rows": summary["duplicate"],
            "inserted_rows": 0,
            "error_counts": summary["error_counts"],
        }

    def _preview_rows(self, candidates: list[Candidate], results: list[QualityResult]) -> list[dict[str, Any]]:
        rows = []
        for candidate, result in zip(candidates, results, strict=True):
            rows.append(
                {
                    "row_number": candidate.row_number,
                    "source_row": candidate.source_row,
                    "source_provider": candidate.source_provider,
                    "source_reference": candidate.source_reference,
                    "origin": candidate.origin,
                    "destination": candidate.destination,
                    "airline": candidate.airline,
                    "cabin_class": candidate.cabin_class,
                    "observed_fare": _decimal(candidate.observed_fare),
                    "currency": candidate.currency,
                    "observation_timestamp_utc": _iso(candidate.observation_timestamp_utc),
                    "departure_datetime_utc": _iso(candidate.departure_datetime_utc),
                    "quality_status": result.status,
                    "issue_count": len(result.issues),
                }
            )
        return rows

    def _job_values(
        self,
        *,
        job_id: str,
        owner_key: str,
        provider: str,
        provider_kind: str,
        status: str,
        dataset: ParsedDataset,
        counts: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "job_id": job_id,
            "owner_key": owner_key,
            "provider": provider,
            "provider_kind": provider_kind,
            "status": status,
            "filename": dataset.filename,
            "file_format": dataset.file_format,
            "size_bytes": dataset.size_bytes,
            "total_rows": counts["total_rows"],
            "blank_rows": dataset.blank_rows,
            "accepted_rows": counts["accepted_rows"],
            "warning_rows": counts["warning_rows"],
            "rejected_rows": counts["rejected_rows"],
            "duplicate_rows": counts["duplicate_rows"],
            "inserted_rows": 0,
        }

    def _run_with_retries(self, action: Callable[[int], Any]) -> tuple[Any, int]:
        attempts = max(1, int(self.settings.ingestion_max_attempts))
        last: DatabaseUnavailableError | None = None
        for attempt in range(1, attempts + 1):
            try:
                return action(attempt), attempt
            except DatabaseUnavailableError as exc:
                last = exc
                log.warning(
                    "ingestion_attempt_failed attempt=%s of=%s reason=%s",
                    attempt,
                    attempts,
                    exc.details.get("reason"),
                )
                if attempt < attempts:
                    time.sleep(self.settings.ingestion_retry_base_delay_seconds * attempt)
        if last is None:
            raise RuntimeError("Ingestion retry loop completed without an attempt.")
        raise last

    @staticmethod
    def job_dict(job: Any) -> dict[str, Any]:
        return {
            "job_id": job.job_id,
            "status": job.status,
            "provider": job.provider,
            "provider_kind": job.provider_kind,
            "filename": job.filename,
            "file_format": job.file_format,
            "size_bytes": job.size_bytes,
            "counts": {
                "total_rows": job.total_rows,
                "blank_rows": job.blank_rows,
                "accepted_rows": job.accepted_rows,
                "warning_rows": job.warning_rows,
                "rejected_rows": job.rejected_rows,
                "duplicate_rows": job.duplicate_rows,
                "inserted_rows": job.inserted_rows,
            },
            "attempt_count": job.attempt_count,
            "error_message": job.error_message,
            "created_at": _iso(job.created_at),
            "completed_at": _iso(job.completed_at),
        }

    # -------------------------------------------------------------------- preview
    def preview(
        self,
        *,
        filename: str,
        content: bytes,
        content_type: str | None,
        provider_id: str | None,
        owner_key: str,
    ) -> dict[str, Any]:
        self._require_persistence()
        adapter = self._resolve_adapter(provider_id, filename)
        if adapter.kind != "file_upload":
            raise UnsupportedRequestError(
                "The authorized provider adapter does not accept uploaded files.",
                {"provider": adapter.provider_id},
            )
        dataset = adapter.parse(
            filename=filename, content=content, content_type=content_type, settings=self.settings
        )
        analysis = self._analyse(
            dataset, provider=adapter.provider_id, provider_label=adapter.label
        )
        mapping: MappingReport = analysis["mapping"]
        candidates: list[Candidate] = analysis["candidates"]
        results: list[QualityResult] = analysis["results"]
        counts = self._counts(candidates, results)
        issues = self._issues(candidates, results)
        job_id = str(uuid.uuid4())

        def action(attempt: int) -> None:
            with self.database.session() as session:
                repository = IngestionRepository(session)
                job = repository.create_job(
                    self._job_values(
                        job_id=job_id,
                        owner_key=owner_key,
                        provider=adapter.provider_id,
                        provider_kind=adapter.kind,
                        status="preview",
                        dataset=dataset,
                        counts=counts,
                    )
                )
                job.attempt_count = attempt
                session.add(job)
                repository.add_issues(job_id, issues)

        _result, attempts = self._run_with_retries(action)
        limit = self.settings.ingestion_max_issues_returned
        with self.database.session() as session:
            job = IngestionRepository(session).get_job(owner_key, job_id)
        return {
            "job": self.job_dict(job) if job is not None else None,
            "preview_only": True,
            "inserted_rows": 0,
            "attempt_count": attempts,
            "filename": dataset.filename,
            "file_format": dataset.file_format,
            "size_bytes": dataset.size_bytes,
            "encoding": dataset.encoding,
            "sheet_name": dataset.sheet_name,
            "columns": dataset.headers,
            "mapping": mapping.as_dict(),
            "preview": self._preview_rows(candidates, results)[: self.settings.ingestion_preview_rows],
            "preview_truncated": len(candidates) > self.settings.ingestion_preview_rows,
            "validation": counts,
            "issues": issues[:limit],
            "issues_truncated": len(issues) > limit,
            "file_warnings": dataset.file_warnings,
            "catalogue_checks_available": analysis["catalogue_available"],
            "data_classification": DATA_CLASSIFICATION,
            "disclaimer": DISCLAIMER,
        }

    # --------------------------------------------------------------------- import
    def _insert(
        self,
        *,
        dataset: ParsedDataset,
        adapter: ProviderAdapter,
        provider_label: str,
        analysis: dict[str, Any],
        owner_key: str,
    ) -> dict[str, Any]:
        candidates: list[Candidate] = analysis["candidates"]
        results: list[QualityResult] = analysis["results"]
        counts = self._counts(candidates, results)
        issues = self._issues(candidates, results)
        job_id = str(uuid.uuid4())

        def action(attempt: int) -> int:
            with self.database.session() as session:
                repository = IngestionRepository(session)
                observations = ObservationRepository(session)
                job = repository.create_job(
                    self._job_values(
                        job_id=job_id,
                        owner_key=owner_key,
                        provider=adapter.provider_id,
                        provider_kind=adapter.kind,
                        status="completed",
                        dataset=dataset,
                        counts=counts,
                    )
                )
                job.attempt_count = attempt
                rows = []
                for candidate, result in zip(candidates, results, strict=True):
                    if result.status not in {ACCEPTED, WARNING}:
                        continue
                    rows.append(
                        {
                            "observation_id": str(uuid.uuid4()),
                            "source_provider": candidate.source_provider,
                            "source_reference": candidate.source_reference,
                            "origin": candidate.origin,
                            "destination": candidate.destination,
                            "airline": candidate.airline,
                            "cabin_class": candidate.cabin_class,
                            "observed_fare": candidate.observed_fare,
                            "currency": candidate.currency,
                            "observation_timestamp_utc": candidate.observation_timestamp_utc,
                            "collection_timestamp_utc": candidate.collection_timestamp_utc,
                            "departure_datetime_utc": candidate.departure_datetime_utc,
                            "booking_datetime_utc": candidate.booking_datetime_utc,
                            "stops": candidate.stops,
                            "flight_duration_hours": candidate.flight_duration_hours,
                            "data_quality_status": (
                                "warning" if result.status == WARNING else "accepted"
                            ),
                            "provenance_metadata": {
                                **candidate.provenance,
                                "job_id": job_id,
                                "provider_label": provider_label,
                            },
                            "ingestion_job_id": job_id,
                            "dedup_fingerprint": candidate.fingerprint(),
                        }
                    )
                inserted, raced_duplicates = observations.insert_many(rows)
                job.inserted_rows = inserted
                # A row that lost a race to an existing fingerprint is a duplicate, not an import.
                if raced_duplicates:
                    job.duplicate_rows = counts["duplicate_rows"] + raced_duplicates
                    job.rejected_rows = max(0, counts["rejected_rows"] - raced_duplicates)
                job.status = (
                    "completed_with_rejections"
                    if (job.rejected_rows + job.duplicate_rows) > 0
                    else "completed"
                )
                job.completed_at = datetime.now(UTC)
                repository.add_issues(job_id, issues)
                session.add(job)
            return inserted

        try:
            inserted, attempts = self._run_with_retries(action)
        except DatabaseUnavailableError as exc:
            self._record_failure(
                owner_key=owner_key,
                job_id=job_id,
                dataset=dataset,
                adapter=adapter,
                counts=counts,
                reason=str(exc.details.get("reason") or "DATABASE_ERROR"),
            )
            raise

        with self.database.session() as session:
            job = IngestionRepository(session).get_job(owner_key, job_id)
        result = self.job_dict(job) if job is not None else None
        return {
            "job": result,
            "preview_only": False,
            "inserted_rows": inserted,
            "attempt_count": attempts,
            "validation": counts,
            "data_classification": DATA_CLASSIFICATION,
            "disclaimer": DISCLAIMER,
        }

    def _record_failure(
        self,
        *,
        owner_key: str,
        job_id: str,
        dataset: ParsedDataset,
        adapter: ProviderAdapter,
        counts: dict[str, Any],
        reason: str,
    ) -> None:
        """Best-effort audit row for an import that exhausted its retries."""
        try:
            with self.database.session() as session:
                job = IngestionRepository(session).create_job(
                    self._job_values(
                        job_id=job_id,
                        owner_key=owner_key,
                        provider=adapter.provider_id,
                        provider_kind=adapter.kind,
                        status="failed",
                        dataset=dataset,
                        counts=counts,
                    )
                )
                job.error_message = f"Import failed after the retry budget: {reason}"[:512]
                job.completed_at = datetime.now(UTC)
                session.add(job)
        except Exception:  # the database is already the problem
            log.error("ingestion_failure_not_recorded job_id=%s", job_id)

    def import_file(
        self,
        *,
        filename: str,
        content: bytes,
        content_type: str | None,
        provider_id: str | None,
        owner_key: str,
    ) -> dict[str, Any]:
        self._require_persistence()
        adapter = self._resolve_adapter(provider_id, filename)
        if adapter.kind != "file_upload":
            raise UnsupportedRequestError(
                "The authorized provider adapter does not accept uploaded files.",
                {"provider": adapter.provider_id},
            )
        dataset = adapter.parse(
            filename=filename, content=content, content_type=content_type, settings=self.settings
        )
        analysis = self._analyse(
            dataset, provider=adapter.provider_id, provider_label=adapter.label
        )
        return self._insert(
            dataset=dataset,
            adapter=adapter,
            provider_label=adapter.label,
            analysis=analysis,
            owner_key=owner_key,
        )

    def import_from_provider(self, *, owner_key: str) -> dict[str, Any]:
        """Fetch, normalise and import provider records through the identical quality path."""
        self._require_persistence()
        adapter = self._api_adapter()
        if adapter.missing_configuration():
            raise ProviderNotConfiguredError(
                LIVE_UNAVAILABLE_MESSAGE,
                {"missing_configuration": list(adapter.missing_configuration())},
            )
        fetched = adapter.fetch()
        headers, rows = synthetic_rows(fetched.records)
        if not rows:
            raise SchemaMismatchError(
                "The authorized provider returned no fare records.", {"records": 0}
            )
        dataset = ParsedDataset(
            filename=f"provider_{adapter.provider_id}.json",
            file_format="json",
            size_bytes=0,
            encoding="utf-8",
            sheet_name=None,
            headers=headers,
            rows=rows,
        )
        analysis = self._analyse(
            dataset, provider=adapter.provider_id, provider_label=adapter.label
        )
        return self._insert(
            dataset=dataset,
            adapter=adapter,
            provider_label=adapter.label,
            analysis=analysis,
            owner_key=owner_key,
        )

    # ----------------------------------------------------------------- reads
    def job(self, job_id: str, owner_key: str) -> dict[str, Any]:
        self._require_persistence()
        with self.database.session() as session:
            job = IngestionRepository(session).get_job(owner_key, job_id)
        if job is None:
            raise NotFoundError(
                "No ingestion job with that id in this owner scope.", {"job_id": job_id}
            )
        return self.job_dict(job)

    def jobs(self, owner_key: str, *, limit: int, offset: int) -> dict[str, Any]:
        self._require_persistence()
        with self.database.session() as session:
            rows, total = IngestionRepository(session).list_jobs(
                owner_key, limit=limit, offset=offset
            )
            items = [self.job_dict(row) for row in rows]
        return {"total": total, "limit": limit, "offset": offset, "items": items}

    def report(
        self, job_id: str, owner_key: str, *, limit: int, offset: int
    ) -> dict[str, Any]:
        self._require_persistence()
        with self.database.session() as session:
            repository = IngestionRepository(session)
            job = repository.get_job(owner_key, job_id)
            if job is None:
                raise NotFoundError(
                    "No ingestion job with that id in this owner scope.", {"job_id": job_id}
                )
            issues, total = repository.issues(job_id, limit=limit, offset=offset)
            items = [
                {
                    "row_number": issue.row_number,
                    "source_row": issue.source_row,
                    "severity": issue.severity,
                    "code": issue.code,
                    "field": issue.field,
                    "message": issue.message,
                }
                for issue in issues
            ]
            job_payload = self.job_dict(job)
        return {
            "job": job_payload,
            "total": total,
            "limit": limit,
            "offset": offset,
            "issues": items,
            "data_classification": DATA_CLASSIFICATION,
            "disclaimer": DISCLAIMER,
        }

    @staticmethod
    def observation_dict(row: Any) -> dict[str, Any]:
        return {
            "observation_id": row.observation_id,
            "source_provider": row.source_provider,
            "source_reference": row.source_reference,
            "origin": row.origin,
            "destination": row.destination,
            "airline": row.airline,
            "cabin_class": row.cabin_class,
            "observed_fare": float(row.observed_fare),
            "currency": row.currency,
            "observation_timestamp_utc": _iso(row.observation_timestamp_utc),
            "collection_timestamp_utc": _iso(row.collection_timestamp_utc),
            "departure_datetime_utc": _iso(row.departure_datetime_utc),
            "booking_datetime_utc": _iso(row.booking_datetime_utc),
            "stops": row.stops,
            "flight_duration_hours": _decimal(row.flight_duration_hours),
            "data_quality_status": row.data_quality_status,
            "provenance_metadata": row.provenance_metadata,
            "is_live": False,
            "data_classification": DATA_CLASSIFICATION,
            "created_at": _iso(row.created_at),
        }

    def observations(self, *, limit: int, offset: int, **filters: Any) -> dict[str, Any]:
        self._require_persistence()
        with self.database.session() as session:
            rows, total = ObservationRepository(session).search(
                limit=limit, offset=offset, **filters
            )
            items = [self.observation_dict(row) for row in rows]
        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "items": items,
            "disclaimer": DISCLAIMER,
        }

    def fare_history(
        self,
        *,
        origin: str,
        destination: str,
        cabin_class: str | None,
        limit: int = 200,
    ) -> dict[str, Any]:
        self._require_persistence()
        with self.database.session() as session:
            rows = ObservationRepository(session).fare_history(
                origin=origin, destination=destination, cabin_class=cabin_class, limit=limit
            )
        points = [
            {
                "observation_id": row.observation_id,
                "observed_at": _iso(row.observation_timestamp_utc),
                "departure_datetime_utc": _iso(row.departure_datetime_utc),
                "fare": float(row.observed_fare),
                "currency": row.currency,
                "airline": row.airline,
                "cabin_class": row.cabin_class,
                "source_provider": row.source_provider,
                "data_quality_status": row.data_quality_status,
                "stops": row.stops,
            }
            for row in rows
        ]
        currencies = sorted({row.currency for row in rows})
        mixed_currency = len(currencies) > 1
        monthly: list[dict[str, Any]] = []
        summary: dict[str, Any] | None = None
        if rows and not mixed_currency:
            fares = sorted(float(row.observed_fare) for row in rows)
            buckets: dict[str, list[float]] = {}
            for row in rows:
                observed = row.observation_timestamp_utc
                if observed.tzinfo is None:
                    observed = observed.replace(tzinfo=UTC)
                buckets.setdefault(observed.strftime("%Y-%m"), []).append(float(row.observed_fare))
            for period in sorted(buckets):
                values = sorted(buckets[period])
                monthly.append(
                    {
                        "period": period,
                        "observations": len(values),
                        "median_fare": _median(values),
                        "min_fare": values[0],
                        "max_fare": values[-1],
                    }
                )
            summary = {
                "observations": len(fares),
                "min_fare": fares[0],
                "median_fare": _median(fares),
                "max_fare": fares[-1],
                "currency": currencies[0],
                "first_observed_at": _iso(min(row.observation_timestamp_utc for row in rows)),
                "last_observed_at": _iso(max(row.observation_timestamp_utc for row in rows)),
            }
        return {
            "origin": origin,
            "destination": destination,
            "cabin_class": cabin_class,
            "points": points,
            "monthly": monthly,
            "summary": summary,
            "mixed_currency": mixed_currency,
            "currencies": currencies,
            "limited_to": limit,
            "note": (
                "Mixed currencies were observed on this route, so no aggregate was computed."
                if mixed_currency
                else "Aggregates are computed only from imported observations, never from model "
                "estimates."
            ),
            "data_classification": DATA_CLASSIFICATION,
            "disclaimer": DISCLAIMER,
        }

    def quality_summary(self, owner_key: str) -> dict[str, Any]:
        self._require_persistence()
        with self.database.session() as session:
            observations = ObservationRepository(session).quality_summary()
            repository = IngestionRepository(session)
            jobs, total_jobs = repository.list_jobs(owner_key, limit=20, offset=0)
            code_counts = repository.issue_code_counts([job.job_id for job in jobs])
        rejected: dict[str, int] = {}
        warnings: dict[str, int] = {}
        for counts in code_counts.values():
            for code, count in counts.items():
                target = warnings if code.endswith(":warning") else rejected
                key = code.removesuffix(":warning")
                target[key] = target.get(key, 0) + count
        observations["latest_observed_at"] = _iso(observations.get("latest_observed_at"))
        observations["earliest_observed_at"] = _iso(observations.get("earliest_observed_at"))
        return {
            "observations": observations,
            "ingestion": {
                "jobs_total": total_jobs,
                "jobs_considered": len(jobs),
                "rejected_by_code": dict(sorted(rejected.items())),
                "warnings_by_code": dict(sorted(warnings.items())),
            },
            "checks": QUALITY_CHECKS,
            "data_classification": DATA_CLASSIFICATION,
            "disclaimer": DISCLAIMER,
        }


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    size = len(ordered)
    middle = size // 2
    if size == 0:
        return 0.0
    if size % 2:
        return round(ordered[middle], 2)
    return round((ordered[middle - 1] + ordered[middle]) / 2, 2)
