"""Provider adapters for the Phase 23 observation pipeline.

Two kinds of adapter exist, and the difference is the point:

* **file adapters** (``csv_upload``, ``xlsx_upload``) are always available. They read bytes the user
  chose to upload and never contact anything;
* **authorized API adapters** are disabled until an operator supplies a real endpoint, credentials
  and the provider's permission to use them. Nothing is invented here: with no configuration, the
  status endpoint says so plainly and every fetch is refused.

No adapter scrapes a website. A provider that only offers a web UI has no adapter, by design.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from backend.app.core.config import Settings
from backend.app.core.exceptions import AppError
from backend.app.core.logging import get_logger
from backend.app.services.batch_parsing import ParsedDataset, parse_dataset

log = get_logger("ingestion")

ProviderKind = Literal["file_upload", "authorized_api"]

FILE_PROVIDER_IDS = ("csv_upload", "xlsx_upload")
API_PROVIDER_ID = "authorized_api"

#: Fields a caller may map from a provider record. Anything else is reported, never guessed.
PROVIDER_RECORD_FIELDS: tuple[str, ...] = (
    "source_reference",
    "origin",
    "destination",
    "airline",
    "cabin_class",
    "observed_fare",
    "currency",
    "observation_timestamp_utc",
    "collection_timestamp_utc",
    "departure_datetime_utc",
    "booking_datetime_utc",
    "stops",
    "flight_duration_hours",
)


class ProviderNotConfiguredError(AppError):
    """A provider was requested that this deployment is not authorised to use."""

    status_code = 503
    code = "PROVIDER_NOT_CONFIGURED"
    message = "No authorized live fare provider is configured on this deployment."


class ProviderFileMismatchError(AppError):
    """The uploaded file's real format does not match the provider that was selected."""

    status_code = 422
    code = "PROVIDER_FILE_MISMATCH"
    message = "The selected provider cannot read this file format."


@dataclass(frozen=True)
class ProviderStatus:
    provider_id: str
    label: str
    kind: ProviderKind
    available: bool
    configured: bool
    reason: str
    required_credentials: tuple[str, ...] = ()
    live_data: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "label": self.label,
            "kind": self.kind,
            "available": self.available,
            "configured": self.configured,
            "reason": self.reason,
            "required_credentials": list(self.required_credentials),
            "live_data": self.live_data,
        }


def ingestion_limits(settings: Settings) -> Settings:
    """A ``Settings`` view whose upload limits are the Phase 23 ones.

    The CSV/XLSX reader is shared with Phase 18 on purpose — it is the hardened, in-memory parser —
    but an ingestion file has its own bound and must not silently inherit the prediction one.
    """
    return settings.model_copy(
        update={
            "batch_max_upload_bytes": settings.ingestion_max_upload_bytes,
            "batch_max_rows": settings.ingestion_max_rows,
            "batch_max_columns": settings.ingestion_max_columns,
            "batch_max_cell_chars": settings.ingestion_max_cell_chars,
        }
    )


class ProviderAdapter(ABC):
    """Contract every data source must satisfy."""

    provider_id: str
    label: str
    kind: ProviderKind

    @abstractmethod
    def status(self) -> ProviderStatus: ...


class FileProviderAdapter(ProviderAdapter):
    """A CSV or XLSX file the user uploads."""

    kind: ProviderKind = "file_upload"
    file_format: str

    def status(self) -> ProviderStatus:
        return ProviderStatus(
            provider_id=self.provider_id,
            label=self.label,
            kind=self.kind,
            available=True,
            configured=True,
            reason=(
                "Available. Reads the file you upload; the bytes are parsed in memory and never "
                "written to disk."
            ),
            live_data=False,
        )

    def parse(
        self,
        *,
        filename: str,
        content: bytes,
        content_type: str | None,
        settings: Settings,
    ) -> ParsedDataset:
        dataset = parse_dataset(
            filename, content, ingestion_limits(settings), content_type=content_type
        )
        if dataset.file_format != self.file_format:
            raise ProviderFileMismatchError(
                f"{self.label} cannot read a {dataset.file_format.upper()} file.",
                {"provider": self.provider_id, "file_format": dataset.file_format},
            )
        return dataset


class CsvIngestionAdapter(FileProviderAdapter):
    provider_id = "csv_upload"
    label = "CSV file upload"
    file_format = "csv"


class XlsxIngestionAdapter(FileProviderAdapter):
    provider_id = "xlsx_upload"
    label = "XLSX workbook upload"
    file_format = "xlsx"


@dataclass
class ApiFetchResult:
    records: list[dict[str, Any]] = field(default_factory=list)
    provider_label: str = API_PROVIDER_ID
    request_reference: str | None = None


class AuthorizedApiProviderAdapter(ProviderAdapter):
    """A generic, *permission-based* adapter for a provider that documents a JSON endpoint.

    It is disabled unless ``FARE_PROVIDER_NAME``, ``FARE_PROVIDER_API_ENDPOINT`` and
    ``FARE_PROVIDER_API_KEY`` are all set by an operator who holds the provider's permission. The
    adapter never guesses a provider's response shape beyond the documented contract
    ``{"records": [{...PROVIDER_RECORD_FIELDS...}]}``; a mismatch is a validation error, not a
    silently coerced record. ``transport`` is injectable so the contract can be tested offline.
    """

    provider_id = API_PROVIDER_ID
    label = "Authorized provider API"
    kind: ProviderKind = "authorized_api"

    def __init__(
        self,
        settings: Settings,
        transport: Callable[[str, dict[str, str], int], bytes] | None = None,
    ):
        self.settings = settings
        self._transport = transport or self._http_get

    # ------------------------------------------------------------------ contract
    def missing_configuration(self) -> tuple[str, ...]:
        missing: list[str] = []
        if not (self.settings.fare_provider_name or "").strip():
            missing.append("FARE_PROVIDER_NAME")
        if not (self.settings.fare_provider_api_endpoint or "").strip():
            missing.append("FARE_PROVIDER_API_ENDPOINT")
        if not (self.settings.fare_provider_api_key or "").strip():
            missing.append("FARE_PROVIDER_API_KEY")
        return tuple(missing)

    def status(self) -> ProviderStatus:
        missing = self.missing_configuration()
        if missing:
            return ProviderStatus(
                provider_id=self.provider_id,
                label=self.label,
                kind=self.kind,
                available=False,
                configured=False,
                reason=(
                    "No authorized live fare provider is configured. Live provider data is "
                    "unavailable on this deployment; imported files are the only fare source."
                ),
                required_credentials=missing,
                live_data=False,
            )
        return ProviderStatus(
            provider_id=self.provider_id,
            label=f"Authorized provider: {self.settings.fare_provider_name}",
            kind=self.kind,
            available=True,
            configured=True,
            reason=(
                "An endpoint and credentials are configured. A fetch is attempted only for an "
                "explicit import and any failure is reported; no fare is ever substituted."
            ),
            live_data=True,
        )

    # ------------------------------------------------------------------- fetch
    @staticmethod
    def _http_get(url: str, headers: dict[str, str], timeout: int) -> bytes:
        parsed_url = urllib.parse.urlsplit(url)
        if parsed_url.scheme not in {"http", "https"} or not parsed_url.hostname:
            raise ValueError("Provider endpoint must be an absolute HTTP or HTTPS URL.")
        request = urllib.request.Request(url, headers=headers, method="GET")
        with urllib.request.urlopen(request, timeout=timeout) as response:  # nosec B310
            return response.read()

    def fetch(self) -> ApiFetchResult:
        missing = self.missing_configuration()
        if missing:
            raise ProviderNotConfiguredError(
                "Live provider data is unavailable: no authorized provider is configured.",
                {"missing_configuration": list(missing)},
            )
        url = str(self.settings.fare_provider_api_endpoint)
        headers = {
            "Accept": "application/json",
            "Authorization": f"Bearer {self.settings.fare_provider_api_key}",
        }
        try:
            payload = self._transport(
                url, headers, int(self.settings.fare_provider_api_timeout_seconds)
            )
        except Exception as exc:  # network, TLS, DNS, timeout, HTTP error
            log.warning("provider_fetch_failed provider=%s error=%s", self.provider_id, type(exc).__name__)
            raise ProviderNotConfiguredError(
                "The authorized provider could not be reached. No fare was imported.",
                {"reason": type(exc).__name__},
            ) from exc

        try:
            body = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProviderNotConfiguredError(
                "The authorized provider returned a response that is not JSON.",
                {"reason": "INVALID_JSON"},
            ) from exc

        records = body.get("records") if isinstance(body, dict) else None
        if not isinstance(records, list):
            raise ProviderNotConfiguredError(
                "The authorized provider response does not follow the documented "
                '{"records": [...]} contract.',
                {"reason": "INVALID_CONTRACT"},
            )
        clean: list[dict[str, Any]] = []
        for record in records:
            if not isinstance(record, dict):
                continue
            clean.append({key: record[key] for key in PROVIDER_RECORD_FIELDS if key in record})
        return ApiFetchResult(
            records=clean,
            provider_label=str(self.settings.fare_provider_name),
            request_reference=str(body.get("request_id") or "") or None,
        )


class ProviderRegistry:
    """The adapters this deployment can actually use, plus the ones it refuses to."""

    def __init__(self, settings: Settings, api_adapter: AuthorizedApiProviderAdapter | None = None):
        self.file_adapters: dict[str, FileProviderAdapter] = {
            adapter.provider_id: adapter
            for adapter in (CsvIngestionAdapter(), XlsxIngestionAdapter())
        }
        self.api_adapter = api_adapter or AuthorizedApiProviderAdapter(settings)

    def get(self, provider_id: str) -> ProviderAdapter | None:
        if provider_id in self.file_adapters:
            return self.file_adapters[provider_id]
        if provider_id == self.api_adapter.provider_id:
            return self.api_adapter
        return None

    def provider_for_filename(self, filename: str) -> FileProviderAdapter | None:
        lower = filename.lower()
        if lower.endswith(".csv"):
            return self.file_adapters["csv_upload"]
        if lower.endswith(".xlsx"):
            return self.file_adapters["xlsx_upload"]
        return None

    def statuses(self) -> list[ProviderStatus]:
        return [adapter.status() for adapter in self.file_adapters.values()] + [
            self.api_adapter.status()
        ]

    def live_data_available(self) -> bool:
        status = self.api_adapter.status()
        return bool(status.available and status.live_data)
