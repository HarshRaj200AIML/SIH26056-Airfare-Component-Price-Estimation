# 10 — Security and Ethical Considerations (Task 10)

Threat model in one line: a public, read-mostly prediction API holding minimal user data, whose main
realistic adversaries are (a) scrapers/abusers of compute, (b) opportunistic attackers looking for
injection or leaked secrets, (c) well-meaning users who will over-trust a fare estimate. Item (c) is
the most likely to cause actual harm, which is why it gets as much space here as the technical controls.

## 10.1 Input validation

- **Schema layer:** Pydantic v2 models with strict types, enums, regex for IATA/currency codes, bounds
  on every numeric (dates, duration, threshold, array lengths), `extra="forbid"` so unknown fields are
  rejected rather than silently ignored.
- **Domain layer:** cross-field rules that schemas cannot express — `booking_date ≤ departure_date`,
  origin ≠ destination, airline must exist on route, duration within the route's plausible band,
  `days_left` computed server-side and never accepted from the client.
- **Body limits:** ≤ 16 KB, ≤ 8 airlines in a comparison, ≤ 100 pagination limit.
- **Normalisation before validation:** trim, upper-case IATA/currency, parse dates as ISO only (no
  locale-dependent parsing).
- **Why it matters:** validation is also the *first* leakage defence — an unvalidated `days_left` from
  the client would let a user ask for a fare at a booking window that does not exist.

## 10.2 API authentication and authorization

- JWT bearer tokens verified against the issuer's JWKS (cached, key-rotation aware); `exp`, `nbf`,
  `iss`, `aud` all checked.
- Anonymous access is allowed for public search/prediction so judges can try it instantly; anything
  user-scoped requires a token.
- **Authorization is ownership-based, enforced in the repository query** (`WHERE user_id = :subject`),
  not in the router after fetching a row. A foreign ID returns 404, so existence is not disclosed.
- No client-supplied `user_id` is ever trusted; the subject comes from the verified token only.
- No long-lived API keys in the browser; no refresh tokens in `localStorage` beyond the provider's own
  pattern.

## 10.3 Rate limiting

- Per-IP: 60 req/min on prediction endpoints; per-token: 600 req/h. Limits stored in a shared store
  (Redis or PostgreSQL) so multiple replicas agree.
- 429 with `Retry-After` and rate-limit headers; the SPA shows a friendly message.
- Rationale: inference is CPU-bound and SHAP adds cost; an unthrottled public endpoint is a trivial
  denial-of-service target and a cost risk.
- Also cap **response size** and **comparison fan-out** (≤ 8 carriers) to bound worst-case latency.

## 10.4 Secrets management

- All configuration via environment variables; validated at startup; the app refuses to boot on a
  missing required secret (`MODEL_VERSION`, `DATABASE_URL`, `JWT_ISSUER`, `JWT_AUDIENCE`).
- `.env` is git-ignored; `.env.example` documents names and placeholders only. `.dev.vars`-style
  duplicate secret files are not used.
- CI runs a secret scanner (`gitleaks`) and fails the build on a hit (NFR-015).
- Third-party fare APIs (Amadeus/Duffel/Travelpayouts) are called **server-side only**; their keys never
  reach the bundle. Any key pasted into a chat is rotated, not reused.
- No secret is written into a Docker image layer; runtime injection only.

## 10.5 SQL injection prevention

- SQLAlchemy Core/ORM with **bound parameters** exclusively; no f-string or `%`-formatted SQL anywhere.
- Dynamic filters (optional route/airline/date ranges) are built from a fixed allowlist of columns, never
  from raw user strings.
- The application DB role has only DML rights on application tables — no `DROP`, no `SUPERUSER`, no
  access to `pg_catalog` write paths.
- CI static check: grep-level assertion that no query string contains `+`/`f"` concatenation with a
  request-derived variable (documented in the PR checklist).

## 10.6 User data protection

| Principle | Implementation |
|---|---|
| Data minimisation | No email, phone, address, passport, DOB, payment data, or IP persisted. Identity = opaque `auth_subject` |
| Purpose limitation | Data used only for history, alerts, monitoring and retraining of *this* model |
| Storage limitation | History is user-deletable (FR-009); a retention job purges anonymous searches older than 180 days |
| Access control | Ownership-scoped queries; 404 on foreign resources |
| Transport | TLS only (NFR-011); HSTS |
| Backups | Encrypted volume; restore access restricted; retention documented |
| Deletion request | Delete `prediction_history` + `flight_searches` for the subject; `fare_predictions` rows are anonymised (user linkage removed, aggregate fare kept for monitoring). Documented because "delete everything" would destroy the evaluation record |
| Logging | No request bodies with user content in logs by default; `request_id`, route, status, latency only |

## 10.7 Prediction uncertainty (the honest-uncertainty contract)

1. Every prediction ships an **interval**, not only a point estimate (FR-007, NFR-028).
2. Interval method is stated (`residual quantiles` / `conformal`), and **empirical coverage is measured
   and published** — if a nominal 80% interval covers 63% of the test set, the model card says 63%.
3. `confidence` reflects data support, not model self-belief: unseen route/airline or out-of-support
   features ⇒ `low`, wider interval, `extrapolation_risk = true`.
4. Deliberately **no false precision**: no more than 2 decimals, and no "₹6,480.50 ± ₹3" theatre. Round
   intervals outward.
5. UI copy states: estimate from historical data for a stated period; not a quote; fares change.
6. We refuse to show a point estimate without its interval — the two are one component.

## 10.8 Dataset bias and representational risk

| Bias | Where it comes from | Consequence | Mitigation / disclosure |
|---|---|---|---|
| **Market bias** | Single-market corpus (6 Indian metros, one OTA, 2022) | Unreliable outside those routes and that period | Documented in `known_limitations`; `extrapolation_risk` flag; no international claims |
| **Temporal bias** | 50-day capture window (Feb–Mar 2022) | Misses festive peaks, fuel shocks, new capacity | Chronological split + leave-one-month-out backtest; period stated in UI |
| **Carrier bias** | Only carriers present in the corpus | A new/absent airline cannot be estimated | Cold-start handling; airline must be on route (FR-003) |
| **Cabin bias** | Business-class rows are a minority | Higher error on the minority segment | Per-cabin metrics reported, not just aggregate |
| **Proxy bias** | Route/airline/cabin correlate with income; fares affect affordability | Predictions could be used to justify price discrimination narratives | Not used for pricing decisions; responsible-use statement below |
| **Survivorship/selection bias** | Scraped "booking options" may exclude sold-out or restricted fares | Model learns the visible price surface only | Stated as a limitation; no claim of "the price you can buy at" |

**What we will not do:** claim the model "knows" the true market price, rank airlines as "overpriced"
as fact, or present predictions as advice to any protected group differently.

## 10.9 Responsible use of predictions

**Intended use.** A directional, reference-price estimate for a traveller comparing options, with an
explicit interval and stated limitations, for domestic Indian routes present in the training data.

**Prohibited/misuse-prone uses we explicitly warn against.**

- Treating the output as a guaranteed or bookable price.
- Using it to decide *whether a specific airline is overcharging* (it models observed fares, not costs).
- Automated bulk scraping of our API outside published limits.
- Any use in credit, insurance, immigration or employment decisions.
- Presenting the prediction to consumers without the interval and the limitation text.

**Ethical commitments.**

1. Publish data provenance, split method and metrics so anyone can challenge the numbers.
2. Publish negative results (if a model does not beat a median baseline, say so).
3. No dark patterns: no fake urgency, no "price will rise in 2 hours" unless the model actually
   estimates that, no countdown timers.
4. Do not scrape sources whose terms forbid it; prefer licensed/official APIs and record the terms.
5. Do not fabricate data to make the demo look better; synthetic rows are test fixtures only and are
   flagged `is_synthetic = true`.
6. State the corpus period in the UI — a 2022 fare shown as a 2026 expectation without context is
   misleading.

## 10.10 Residual security risks (accepted, documented)

| Risk | Why accepted | Compensating control |
|---|---|---|
| Model extraction by repeated querying | Public demo must be usable | Rate limits, coarse output rounding, monitoring of query patterns |
| No WAF / advanced bot defence | Out of scope for a student deployment | Ingress rate limits, TLS, input limits |
| Single-node DB without HA | Cost | Nightly backups + documented restore |
| JWT issuer dependency | Simplest correct auth | JWKS caching; anonymous mode keeps the demo usable if auth is down |

## 10.11 Security test plan (Phase 3)

1. Authorization matrix test: every endpoint × {no token, invalid token, expired token, other user's ID}.
2. Injection probes: SQL metacharacters in codes, dates, and free-text note fields.
3. Payload fuzzing: oversized bodies, wrong types, deeply nested JSON, unicode edge cases.
4. Rate-limit verification under load.
5. Secret scan in CI + manual review of the built frontend bundle for key material.
6. Dependency audit (`pip-audit`, `npm audit`) with a documented triage of findings.
7. Log review: confirm no PII or tokens appear in log output.
