# Security review — Phase 12 to Phase 16

Scope: the code added in Phases 12–15 and its integration in Phase 16. Existing controls are listed
where the new endpoints depend on them; nothing was weakened for test convenience.

## 1. Authentication and authorization

| Control | Implementation | Verified |
| --- | --- | --- |
| API key check | `require_api_key` in `backend/app/core/middleware.py` | `test_security.py::test_api_key_is_enforced_when_configured` |
| Constant-time compare | `secrets.compare_digest(provided, settings.api_key)` — no prefix timing leak | code inspection; unchanged helper |
| Key never stored | alerts persist `owner_key = sha256(key)`; the raw key is never written to the database or logs | `test_phase14_alerts.py` |
| Ownership boundary | every alert/notification query filters on `owner_key`; a client-supplied alert id from another scope yields 404 | `test_phase14_alerts.py::test_alert_hides_another_owners_records` |
| Production guard | settings reject an empty `API_KEY` when `ENVIRONMENT=production` | `config.py` validator (Phase 4) |
| Public-by-design endpoints | optimize/anomalies/eco take no personal data and never read or write another tenant's rows | design review |
| Honest identity claim | documented in API docs and UI that a shared key is **tenant scope, not a user account** | docs + page copy |

No endpoint added in Phases 12–16 lets a caller read or delete another scope's records. Alert reads,
`PATCH`, `DELETE`, `evaluate` and the notification inbox all require the key and filter by owner.

## 2. Input validation

* Every request model uses `extra="forbid"`, bounded numeric fields (`budget > 0`, `days_left` 1–49,
  `passengers` 1–9, `stops` 0–2, `tolerance_pct` > 0) and enums for cabin, alert type, channel and
  stops. Unknown cities/carriers are rejected with `422 UNSUPPORTED_REQUEST`, not silently coerced.
* `threshold_fare` and `tolerance_pct` are mutually exclusive per alert type; sending the wrong one is
  a validation error.
* Prediction-origin inputs reuse the existing trained-catalogue validators, so a route or carrier the
  model never saw cannot reach the model.
* Frontend forms mirror the same bounds (`min`/`max`/`step`) and block submission with a local error
  message instead of calling the API with a known-invalid payload.

## 3. Injection and data access

* SQL: every new query goes through SQLAlchemy Core/ORM with bound parameters; no string-formatted SQL
  exists in the new services or repository. Existing coverage:
  `test_security.py::test_sql_injection_attempt_is_a_validation_error`.
* XSS: the SPA renders API strings through React text nodes (no `dangerouslySetInnerHTML` anywhere);
  notification bodies are plain text and are escaped by React.
* Template/CSV injection: no CSV or HTML export added.

## 4. Transport and browser policy

* CORS remains an explicit allowlist (`settings.cors_origins`, default localhost dev origins), with
  `allow_credentials=False`. Phase 12–16 widened **methods** to include `PATCH` and `DELETE` (needed by
  the alert lifecycle) and kept the same header allowlist (`Content-Type`, `X-API-Key`, `X-Request-ID`).
  Unknown origins are still rejected — `test_security.py::test_cors_rejects_unknown_origin`.
* Request size: `BodySizeLimitMiddleware` rejects declared bodies over `MAX_REQUEST_BYTES` (32 KiB) with
  `413 PAYLOAD_TOO_LARGE`.
* Response headers at the API layer: `X-Request-ID` is always set, including on error responses
  (`test_security.py::test_security_headers_present_on_errors`). HSTS/CSP/`X-Content-Type-Options` are
  **not** applied by this API (it serves JSON only); they remain a reverse-proxy/deployment concern,
  unchanged from Phase 8. Stated here rather than claimed.

## 5. Rate limiting

`RateLimitMiddleware` (sliding window, per client IP, default 120 requests / 60 s) covers the expensive
new routes: `/routes/optimize`, `/anomalies/detect`, `/eco/estimate`, `/eco/compare`. The alert
endpoints are not in the limited prefix list, matching `/predictions`; they are cheap indexed queries.
The limiter's state is in-process, so the effective limit multiplies by worker count — a pre-existing,
documented limitation (`SECURITY_REPORT.md`), not new.

## 6. Secrets and logging

* No new secret is required. SMTP settings (`ALERT_EMAIL_*`) exist but stay unused while
  `ALERT_EMAIL_ENABLED=false`; no credentials are invented or defaulted.
* New log lines carry alert id, status, provider and elapsed ms. No API key, hash, email body or fare
  history is logged. `test_security.py::test_api_key_never_echoed_in_errors` still passes.
* 500 responses keep the generic body (`test_security.py::test_500_errors_do_not_leak_tracebacks`).

## 7. Abuse and correctness hazards specific to these features

| Hazard | Mitigation |
| --- | --- |
| Alert notification spam | cooldown window + `dedup_key` UNIQUE + `duplicate_suppressed` instead of queueing |
| Notification replay | idempotent insert on `dedup_key`; a failed delivery is recorded `failed`, not retried silently |
| Unbounded evaluation loop | `POST /alerts/evaluate` evaluates only due, non-expired alerts; the optional poller is off by default |
| "Observed fare" pretending to be live | no observation provider exists, so `observed_fare_below` returns `provider_inactive`; the UI shows provider availability |
| Fabricated connection | connecting candidates are labelled `theoretical_connecting`, `bookable: false`, `duration_excludes_layover: true` |
| Misread emissions as measured | every eco response carries `data_quality: approximate`, `confidence: indicative`, factor source and version |
| Anomaly read as fraud | classification is `normal` / `unusual` / `highly_unusual`; text says statistical, not fraud |
| Cost amplification by expensive requests | optimize bounded by catalogue size; measured latency documented; rate limited |

## 8. Dependency and configuration changes

No new runtime dependency was added for Phases 12–16 on the backend (the notification interface is
stdlib + SQLAlchemy). Frontend added no dependency. The `.venv` required a repair (`pydantic` 2.14.3
with `pydantic_core` 2.50.4) because this machine's Application Control policy blocks the pip-installed
`_pydantic_core` DLL; that is an environment repair, not a project dependency change.

## 9. Results

* Security regression suite: **11 tests passing** (`backend/tests/test_security.py`).
* Alert isolation and provider-inactive behaviour: covered in `test_phase14_alerts.py` (16 tests).
* No high-severity finding was introduced by this work. Open items are the pre-existing ones:
  in-process rate-limit state, open access when no API key is configured (prototype mode), and no
  user-account isolation — all documented, none silent.
