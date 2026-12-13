# 13 — Security audit

Scope: the ten Phase 26 read endpoints, the evidence service, the build script and the frontend page.
Phase 1–25 security behaviour is unchanged and is covered by the existing suite
(`test_security.py`, `test_phase17_hardening.py`, `test_phase17_1_auth.py`), all passing.

## Attack surface

| Property | Status |
|----------|--------|
| Mutating endpoints | **none** — only GET routes are registered; POST returns 405 (tested) |
| Request body parsing | none; no upload, no JSON body |
| Arbitrary file path | impossible — no endpoint accepts a path; route coordinates are constrained to `^[A-Za-z][A-Za-z ]*$` |
| Arbitrary model loading | none — the service loads JSON evidence only; `models/phase26/**` is never read by the API |
| SQL / database access | none in Phase 26 |
| Command execution | none at request time |
| Secrets | none introduced; no credentials in artifacts, fixtures or frontend |
| Server-side template / HTML injection | none; JSON responses, React escapes rendered strings |
| Unbounded query | no; pagination bounded, filters bounded to enums/max-length, aggregates precomputed |
| Rate limiting / body cap / CORS | inherited unchanged from the existing middleware stack |

## Input validation

- `limit` bounded 1–100 (routes), 1–50 (experiments); `offset ≥ 0`.
- `sort` restricted to a fixed vocabulary; unknown → 422.
- `order` restricted to `asc|desc`.
- `search` max length 60; `cabin`/`airline` max length.
- `cabin` + `airline` combined → 422 rather than an invented cross-tabulation.
- Path segments validated by FastAPI pattern; numeric or punctuated city names → 422.
- Unknown cabin/airline/route → 404 with the offending value.

## Data exposure

- Responses contain aggregates and route/airline labels only. No row-level records, no identifiers,
  no user data, no database URLs.
- Deployment fixtures redact file-system path fields, and the service redacts them again at the
  response boundary so build-machine paths are never returned by the temporal-intelligence API.
- The public model version and SHA-256 remain available as integrity metadata; experimental model
  artifacts are never loaded or served.
- Error messages for missing evidence name the rebuild script, not internal paths beyond the
  repository-relative artifact name.

## Availability and failure behaviour

- A malformed or missing artifact yields 503, not a crash or a partial number.
- The service caches loaded artifacts, so a request cannot amplify disk I/O.
- All endpoints are deterministic; no request can mutate shared state.
- The frontend degrades on error (error state with retry) and never substitutes placeholder values.

## Dependency and build hygiene

- No new Python or npm dependency was added for Phase 26.
- Ruff passes on every new/changed Python file.
- TypeScript strict build passes.
- No telemetry, analytics, external fetch or third-party call exists on the page; every request goes
  to the local API.

## Residual risks

| Risk | Assessment |
|------|------------|
| Evidence artifacts are trusted local files | They are written by the build script from the prepared corpus, version-controlled in the workspace, and never uploaded from a client. A tampered artifact would produce misleading numbers, as with any local evidence file. |
| No authentication on the read endpoints | Consistent with the rest of the read-only analytics surfaces in this project (reliability, data intelligence, model evaluation). Deployment authentication policy is unchanged. |
| Public disclosure of model hash | Intentional; integrity transparency, already public. |

No finding requires remediation for Phase 26.

Continue with `14_LIMITATIONS_AND_BLOCKERS.md`.
