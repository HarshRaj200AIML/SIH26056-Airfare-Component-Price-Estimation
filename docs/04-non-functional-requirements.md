# 04 — Non-Functional Requirements (Task 4)

**These are engineering targets, not achieved results.** No benchmark has been run in Phase 1; the
"how tested" column is the verification plan for Phase 2/3. Any target that turns out to be
unachievable will be revised with the measured number recorded in the model card.

Reference load assumption for latency targets: **1 vCPU / 2 GB container, model loaded in-process,
PostgreSQL on the same host**, single-request (non-batched) inference unless stated.

| ID | Attribute | Target (measurable) | How it will be tested |
|---|---|---|---|
| **NFR-001** | API response time (prediction) | p50 ≤ 120 ms, p95 ≤ 300 ms, p99 ≤ 600 ms for `POST /predictions` excluding network RTT, at 20 requests/s sustained | `locust`/`k6` load profile against the containerised stack; report percentile table from ≥ 10,000 requests; publish the hardware used |
| **NFR-002** | API response time (comparison) | p95 ≤ 800 ms for an airline-comparison request with ≤ 8 carriers | Same harness, separate scenario; per-carrier cost measured |
| **NFR-003** | API response time (analytics) | p95 ≤ 400 ms for a 90-day route trend with ≤ 200 buckets | Indexed query timing via `EXPLAIN (ANALYZE, BUFFERS)` plus endpoint load test |
| **NFR-004** | Cold start | Container ready to serve (model loaded, DB reachable) ≤ 15 s after start | Time `/readyz` from container start in CI; assert in deployment smoke test |
| **NFR-005** | Throughput | ≥ 50 prediction req/s on the reference container with p95 ≤ 500 ms; horizontal scale-out to 2 replicas ≥ 90 req/s | Stepped load test until p95 breaches target; record the knee point |
| **NFR-006** | Scalability (data) | Training pipeline completes on 1M rows on a 4 vCPU / 8 GB machine within 30 min per model family | Timed pipeline run with `time`/profiling; memory peak via `resource`/`psutil` |
| **NFR-007** | Scalability (architecture) | API is stateless; all state in PostgreSQL; adding replicas requires no code change | Deploy 2 replicas behind the proxy in a staging compose file and verify sessions/predictions work on either |
| **NFR-008** | Availability (demo) | 99.0% monthly availability for the hosted demo, excluding announced maintenance | Uptime probe every 60 s writing to a status log; monthly report |
| **NFR-009** | Reliability (graceful degradation) | DB unavailable ⇒ HTTP 503 `SERVICE_DEGRADED` within 2 s; model unavailable ⇒ 503 `MODEL_UNAVAILABLE`; never a 200 with an empty/invalid body | Fault injection: stop the DB container mid-run, kill the model file, assert status codes and health output |
| **NFR-010** | Reliability (data integrity) | Zero orphan predictions: every `fare_predictions` row references an existing `flight_searches` row; enforced by FK, verified by a nightly integrity query | FK constraints + a scheduled check that returns 0 rows |
| **NFR-011** | Security — transport | TLS 1.2+ only in any hosted environment; HSTS enabled | TLS scan / `openssl s_client` check on the hosted URL |
| **NFR-012** | Security — auth | All user-scoped endpoints require a valid token; 100% of endpoints covered by an authorization test matrix | Test suite enumerating endpoint × {no token, expired token, other user's resource} |
| **NFR-013** | Security — rate limiting | 60 requests/min per IP and 600/hour per authenticated user on prediction endpoints; HTTP 429 with `Retry-After` | Load test that exceeds the limit and asserts 429 + header; verify limits are per-identity |
| **NFR-014** | Security — input hardening | Reject payloads > 16 KB; request body schema-validated; zero SQL string interpolation | Schema fuzz test with oversized/malformed payloads; static check that no query is built by concatenation |
| **NFR-015** | Secrets | Zero secrets in the repository or frontend bundle; verified by a secret scanner in CI | `gitleaks`/`detect-secrets` in the CI pipeline; fail the build on a hit |
| **NFR-016** | Model reproducibility | Same data version + seed + dependency lock ⇒ identical metrics to 4 decimal places on a rerun | Run training twice in a clean container; compare saved metrics JSON by hash |
| **NFR-017** | Model traceability | Every prediction stores `model_version`; every version has a model card with data period, features, metrics, limitations | Automated check that `model_version` in the DB exists in the registry and has a card |
| **NFR-018** | Maintainability — tests | ≥ 80% line coverage on backend service modules; ≥ 1 unit test per FR; CI green required to merge | `pytest --cov` gate in CI; coverage report published as an artefact |
| **NFR-019** | Maintainability — style | Deterministic formatting/linting (`ruff format`, `ruff check`, `mypy` on backend; ESLint + Prettier on frontend); no merge with lint errors | Pre-commit hooks + CI job |
| **NFR-020** | Maintainability — docs | Every API change updates `09-api-specification.md` and the OpenAPI output in the same PR | PR template checklist item; reviewer enforcement |
| **NFR-021** | Usability | A first-time user reaches a fare estimate in ≤ 3 interactions after page load; all form errors appear inline in plain language; keyboard-navigable | Moderated walkthrough with ≥ 5 people recording interaction count and failure points |
| **NFR-022** | Accessibility | WCAG 2.1 AA for contrast, focus order and labels on all interactive controls; charts have table/text alternatives | Automated axe scan + manual keyboard/screen-reader pass; results recorded |
| **NFR-023** | Data privacy | Store no name, email, phone, passport, or payment data; user identity is an opaque subject ID; history deletable on request | Schema review (no PII columns) + a deletion test asserting zero remaining rows for that subject |
| **NFR-024** | Data minimisation | Only fields required by FRs are persisted; raw request bodies not logged by default | Log-inspection test; log schema documented |
| **NFR-025** | Observability | Structured JSON logs with `request_id`; `/healthz` (liveness) and `/readyz` (readiness); error rate and p95 latency visible on a dashboard | Verify log fields in a sample trace; assert health endpoints reflect DB/model state |
| **NFR-026** | Portability | Whole stack runs with `docker compose up` from a clean checkout in ≤ 10 min, with no manual DB steps (migrations run automatically) | CI job on a clean runner that builds, starts, and issues one successful prediction |
| **NFR-027** | Explainability SLO | 100% of prediction responses include a non-empty explanation (FR-011) or an explicit `explanation_unavailable` reason | Contract test over a sampled set of responses |
| **NFR-028** | Uncertainty honesty | Every prediction carries an interval; interval coverage measured on the holdout must be reported (target 80% nominal, actual value published, not assumed) | Empirical coverage computation on the chronological test set; result written into the model card |

## Notes on target-setting honesty

- Latency targets assume the reference hardware above; on a smaller free-tier VM p95 will be worse and
  that measured number, not this table, will be reported.
- NFR-028 deliberately avoids promising calibration. Interval coverage is measured and published;
  if empirical coverage is 61% for a nominal 80% interval, the document says 61%.
- Availability is stated at 99.0% because a student-hosted demo cannot credibly promise more.
