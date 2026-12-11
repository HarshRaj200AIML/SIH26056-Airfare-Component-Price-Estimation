# 05 — Provider Adapters

## 5.1 Contract

`ProviderAdapter` (`backend/app/services/ingestion/__init__.py`):

```python
class ProviderAdapter(ABC):
    provider_id: str
    label: str
    kind: Literal["file_upload", "authorized_api"]

    @abstractmethod
    def status(self) -> ProviderStatus: ...
```

File adapters additionally implement
`parse(filename, content, content_type, settings) -> ParsedDataset`; the authorized-API adapter
implements `fetch() -> ApiFetchResult`.

`ProviderStatus` is what the UI shows and the API returns: `provider_id`, `label`, `kind`,
`available`, `configured`, `reason`, `required_credentials`, `live_data`.

## 5.2 Adapters shipped

| Adapter | id | kind | Available by default | Notes |
|---|---|---|---|---|
| CSV | `csv_upload` | file_upload | **yes** | Parsed in memory; UTF-8/UTF-16/cp1252 with content verification. |
| XLSX | `xlsx_upload` | file_upload | **yes** | Real `.xlsx` only (`PK` header), first worksheet, `read_only`, `data_only`, links disabled; legacy `.xls`/`.xlsm` refused with a message. |
| Authorized provider API | `authorized_api` | authorized_api | **no** | Disabled unless an operator configures name + endpoint + key. |
| Web scraper | — | — | — | **Deliberately absent.** Scraping an airline site is not implemented and will not be. |

Both file adapters reuse the Phase 18 hardened reader (`services/batch_parsing.py`) with Phase 23
limits via `ingestion_limits(settings)`, so there is exactly one CSV/XLSX parser in the codebase.

## 5.3 The authorized-provider adapter

Environment variables (each must be set; nothing is defaulted or invented):

| Variable | Purpose |
|---|---|
| `FARE_PROVIDER_NAME` | Human/provider name recorded in provenance and shown in the UI. |
| `FARE_PROVIDER_API_ENDPOINT` | The provider's documented JSON endpoint. |
| `FARE_PROVIDER_API_KEY` | The credential. It is sent as `Authorization: Bearer …`, never logged, never returned by any endpoint. |
| `FARE_PROVIDER_API_TIMEOUT_SECONDS` | Request timeout (default 10 s). |

Documented response contract:

```json
{ "request_id": "optional", "records": [ { "origin": "...", "destination": "...",
  "airline": "...", "cabin_class": "Economy", "observed_fare": 4280.0, "currency": "INR",
  "observation_timestamp_utc": "2026-11-01T06:00:00Z", "source_reference": "...",
  "departure_datetime_utc": null, "booking_datetime_utc": null, "stops": 0,
  "flight_duration_hours": 2.17, "collection_timestamp_utc": null } ] }
```

Behaviour when disabled (the default, and the state of this deployment):

```
GET  /api/v1/data-intelligence/providers   → authorized_api.available = false,
                                             required_credentials = [FARE_PROVIDER_NAME,
                                                                     FARE_PROVIDER_API_ENDPOINT,
                                                                     FARE_PROVIDER_API_KEY],
                                             live_data_available = false
POST /api/v1/data-intelligence/ingestions/provider
                                          → 503 PROVIDER_NOT_CONFIGURED
```

Behaviour when configured: `fetch()` performs one GET, validates the JSON contract, keeps only the
documented record fields, and the records go through the **same** normalisation and quality path as a
file (`normalization.synthetic_rows` builds the header/row shape). Network, TLS, timeout, non-JSON or
contract-mismatch failures become `503 PROVIDER_NOT_CONFIGURED` with a reason code — never a partial
or substituted fare.

## 5.4 What is honestly unavailable

- No airline or OTA API was invented, discovered or assumed.
- No credentials exist in this deployment, so **live provider data is unavailable** and both the API
  (`live_data_available: false`, `message`) and the UI (banner + provider card) say so.
- A provider that offers only a web UI has no adapter here; obtaining permission and a documented
  endpoint is a prerequisite for Phase 24, not a workaround to be improvised now.

## 5.5 Tests

`backend/tests/test_phase23_ingestion.py`:

- `test_provider_status_is_honest_about_live_data` — disabled adapter, named credential variables, no
  credential value anywhere in the response.
- `test_authorized_provider_import_is_refused_when_unconfigured` — 503 `PROVIDER_NOT_CONFIGURED`.
- `test_provider_file_mismatch_is_rejected`, `test_unknown_provider_is_rejected` — adapter↔file
  contract enforced.
- The adapter's `transport` is injectable, so the JSON-contract path can be exercised offline without
  pretending a provider exists.
