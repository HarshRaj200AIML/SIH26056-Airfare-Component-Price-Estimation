# 03 — Proxy and Rate-Limit Security

## Scope

Client-IP determination for the per-IP rate limiter and the access log: uvicorn proxy handling,
forwarded-header trust, middleware order, and the effect on rate-limit buckets. No reverse proxy was
deployed.

## Baseline

- The API reads the client address from `request.client.host` in two places:
  `RateLimitMiddleware` (bucket key) and `RequestContextMiddleware` (access-log `client=`).
- `backend/Dockerfile` started uvicorn with `--host 0.0.0.0 --port 8000` and no proxy flags.
  Uvicorn's default is `--proxy-headers` enabled with `--forwarded-allow-ips=127.0.0.1`.
- Production path is Caddy (`edge`) → nginx (`web`) → uvicorn. Both proxies are containers on a
  private network, never `127.0.0.1`, so uvicorn never rewrote the client address:
  - every request appeared to come from the nginx container address, so **all clients shared one
    rate-limit bucket**;
  - the only "fix" available through uvicorn alone was `--forwarded-allow-ips=*`, which would trust
    any client-supplied `X-Forwarded-For` and make the limiter trivially spoofable.
- `frontend/nginx.conf` already sends `X-Forwarded-For $proxy_add_x_forwarded_for`, `X-Real-IP` and
  `X-Forwarded-Proto`; Caddy appends the client address as well.
- No component validated `TRUSTED_PROXY_IPS`; the setting did not exist.

## Work performed

### Design

One owner for the trust decision, in the application, and a resolver that can be tested without
starting a proxy.

- `backend/app/core/client_ip.py` (new) provides `parse_trusted_proxies`,
  `is_trusted_proxy` and `resolve_client_ip`.
  - No trusted proxies configured → the TCP peer address **is** the client; the forwarded header is
    ignored entirely.
  - Peer is a configured proxy → the `X-Forwarded-For` list is walked **from the right**, skipping
    trusted proxy addresses, and the first untrusted hop is the client. A forged prefix is therefore
    harmless: a client that injects `1.2.3.4` only prepends an entry, while the address appended by
    the outermost proxy stays to its right.
  - A malformed chain (empty, non-IP, any unparsable hop) is never partially trusted: resolution
    falls back to the TCP peer.
  - Chains longer than `MAX_FORWARDED_HOPS = 16` are truncated to the right-most entries, so a huge
    header cannot be used as a CPU/memory amplifier.
  - IPv4/IPv6 comparison is version-guarded (the stdlib raises on cross-version membership tests).
- `Settings.trusted_proxy_ips` accepts a comma-separated list of IPs/CIDR blocks and validates it at
  **configuration time**: `*`, `0.0.0.0/0`, `::/0` and any unparsable entry raise, so a typo fails the
  boot instead of silently disabling trust.
- `RateLimitMiddleware` and `RequestContextMiddleware` take the parsed networks and call
  `resolve_client_ip`. Middleware order is unchanged (CORS outermost, request-context, rate limit,
  body cap).
- The bucket table is now bounded: once it exceeds 10 000 entries, buckets whose last hit is older
  than the 60 s window are dropped. Previously one bucket per distinct address accumulated for the
  life of the process.
- `backend/Dockerfile` runs uvicorn with `--no-proxy-headers`, so uvicorn cannot compete with the
  application resolver and `request.client.host` is always the real TCP peer.
- `TRUSTED_PROXY_IPS` is documented in `backend/.env.example` and `deploy/.env.production.example`,
  validated by `deploy/scripts/preflight_production_env.py` (FAIL on wildcard/invalid, WARN when
  unset because a directly exposed process legitimately has no proxy), and mentioned in the host
  bootstrap next-steps.

### Threat analysis

| Attack | Result |
|---|---|
| Direct client sends `X-Forwarded-For: 1.2.3.4` with no trusted proxy | Ignored; identity is the peer address. Rotating the header cannot reset the limit (test `test_spoofed_header_variations_share_one_bucket_without_trust`). |
| Client behind the proxy sends a forged leading `X-Forwarded-For` | Right-to-left walk returns the address appended by the outermost proxy, not the forged one. |
| Client connects directly to the API port and forges a chain | Peer is not a trusted proxy → header ignored. |
| Malformed / empty / oversized header | Falls back to the peer; oversized chains truncated. |
| Operator sets `TRUSTED_PROXY_IPS=*` | Startup raises; preflight FAILs. |

## Files modified

- `backend/app/core/client_ip.py` (new)
- `backend/app/core/config.py` — `trusted_proxy_ips`, validator, `trusted_proxy_networks`
- `backend/app/core/middleware.py` — resolver in both middlewares, bounded bucket table
- `backend/app/main.py` — passes the parsed networks to both middlewares
- `backend/Dockerfile` — `--no-proxy-headers`
- `backend/.env.example`, `deploy/.env.production.example` — `TRUSTED_PROXY_IPS`
- `deploy/scripts/preflight_production_env.py` — proxy-trust validation
- `deploy/bootstrap-host.sh` — operator guidance
- `backend/tests/test_phase17_1_proxy_trust.py` (new, 11 tests)

Backups: `artifacts/phase_17_1/backups/{config.py,middleware.py,main.py,Dockerfile,.env.example,preflight_production_env.py}.20261126T084559Z.bak`.

## Tests executed

`./.venv/Scripts/python.exe -m pytest backend/tests/test_phase17_1_proxy_trust.py -q` → **11 passed**,
exit 0. The eight required behaviours are covered one-to-one:

| Requirement | Test |
|---|---|
| 1. Direct client identification | `test_direct_client_is_the_tcp_peer_and_header_is_ignored` |
| 2. Trusted proxy identification | `test_trusted_proxy_resolves_forwarded_client` |
| 3. Untrusted proxy rejection | `test_untrusted_peer_cannot_claim_a_forwarded_identity` |
| 4. Spoofed forwarded-header rejection | `test_spoofed_prefix_cannot_choose_the_bucket` |
| 5. Independent client buckets | `test_each_client_behind_the_proxy_gets_its_own_bucket` |
| 6. Rate-limit threshold behaviour | `test_threshold_and_retry_after_are_reported`, `test_spoofed_header_variations_share_one_bucket_without_trust` |
| 7. Missing/malformed headers | `test_missing_and_malformed_forwarded_headers_fall_back_to_the_peer`, `test_all_trusted_chain_reports_the_left_most_hop` |
| 8. Production configuration validation | `test_production_configuration_validation` |
| (extra) bounded bucket table | `test_bucket_table_is_bounded` |

The integration tests build the real app and send real prediction requests through the full
middleware stack using Starlette's `TestClient(client=(host, port))` to choose the TCP peer — the same
input uvicorn would produce with `--no-proxy-headers`.

## Exact results

- Configured limit 1, trusted proxy: client A gets `200` then `429`; client B (different forwarded
  address) still gets `200`. Before the change both were the same bucket.
- No trusted proxy, limit 1: same peer, header rotated from `1.1.1.1` to `2.2.2.2` → still `429`.
- `429` bodies carry `error.code = RATE_LIMITED` and `Retry-After ≥ 1`; `/health` is unaffected.
- Preflight fixtures: `172.16.0.0/12` → `PASS` (exit 0); `*` → `FAIL` (exit 1); `not-an-ip` → `FAIL`
  (exit 1).

## Evidence

- `backend/tests/test_phase17_1_proxy_trust.py`
- `artifacts/phase_17_1/logs/pytest_backend.txt` (11 tests included)
- `artifacts/phase_17_1/logs/preflight_proxy_{ok,wildcard,invalid}.txt`
- `artifacts/phase_17_1/fixtures/preflight_proxy_*.env.txt`

## Limitations

- **No real proxy integration test.** nginx and Caddy were not started (no Docker image runtime, and
  deployment is prohibited). The tests reproduce the header/peer input exactly, but do not prove the
  deployed chain end to end. The operator must confirm with a two-client test behind the real edge.
- `TRUSTED_PROXY_IPS` must match the actual proxy addresses on the host. The example uses
  `172.16.0.0/12`; a deployment on a different Docker network must change it. If it is left empty
  behind the proxy, the safe behaviour is one shared bucket — degraded, not insecure.
- Limiter state is per-process and in-memory: with N uvicorn workers the effective limit is N × the
  configured value, and buckets reset on restart. Unchanged from Phase 17 (see `06_REDIS_READINESS.md`).
- Trusting a whole subnet (`172.16.0.0/12`) trusts any container in it. A narrower per-container
  address or network is preferable where the platform allows it.

## Remaining work

Point `TRUSTED_PROXY_IPS` at the real edge/web addresses on the deployment host and run the two-client
matrix against the live stack; add a shared limiter store (Redis) so limits are not per worker.
