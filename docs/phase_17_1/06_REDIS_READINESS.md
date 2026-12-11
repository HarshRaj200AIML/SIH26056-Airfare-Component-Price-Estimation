# 06 — Redis Readiness

## Scope

The shared-store future of the rate limiter: interface stability, atomic Lua contract, key format,
TTL/reset behaviour, concurrency expectations, fail-open vs fail-closed, and the multi-worker
limitation of the in-process limiter. **Redis itself is not implemented or tested in this phase.**

## Baseline

`RateLimitMiddleware` (Phase 4, hardened in Phase 17.1) keeps `dict[str, deque[float]]` in process
memory: a 60 s sliding window per client key, `429` with `Retry-After` at the limit, applied to the
predict/advice/calendar/optimize/anomaly/eco prefixes. Verified behaviour 200/200/200/429 at
`RATE_LIMIT_PER_MINUTE=3` (Phase 17) and 200→429 at limit 1/2 (Phase 17.1 tests).

Redis is not installed (`redis-server`, `redis-cli` MISSING; no container runtime), so no Redis code
was shipped: an untestable limiter would violate the "no unverified framework" rule.

## Work performed

1. Kept the existing limiter's public contract unchanged and made the bucket key injectable by
   resolving the client address in one place (`client_ip.resolve_client_ip`).
2. Bounded the in-process bucket table (10 000 entries; stale buckets pruned) so the interim limiter
   cannot grow without limit.
3. Specified the shared limiter contract below, including the exact Lua script and its failure
   semantics, so the implementation is a drop-in rather than a redesign.

## Design: the contract a Redis limiter must satisfy

### Interface

```python
class Limiter(Protocol):
    def allow(self, key: str, limit: int, window_seconds: float) -> Decision: ...
    # Decision(allowed: bool, remaining: int, retry_after_seconds: int)
```

The middleware keeps its current shape: resolve the client key, call `allow`, and on refusal return
the existing `429 RATE_LIMITED` body with `Retry-After`. Nothing else in the request path changes.

### Key format

```
ratelimit:{scope}:{client}
    scope  = route family, e.g. "predict", "routes.optimize"  (bounded set, not the raw path)
    client = client_ip.resolve_client_ip(...)  (already spoof-resistant)
```

Example: `ratelimit:predict:198.51.100.9`. Keys are namespaced so a shared Redis can host other
applications; the raw path is never used, so a caller cannot create unbounded key cardinality by
requesting arbitrary paths. IPv6 addresses are normalised by `ipaddress` before use.

### Atomic Lua script (sliding window, exact)

```lua
-- KEYS[1] = ratelimit key
-- ARGV[1] = now (unix seconds, float, from the Redis server clock via TIME)
-- ARGV[2] = window seconds
-- ARGV[3] = limit
-- returns {allowed(0|1), remaining, retry_after_seconds}
local key    = KEYS[1]
local window = tonumber(ARGV[2])
local limit  = tonumber(ARGV[3])
local t      = redis.call('TIME')
local now    = tonumber(t[1]) + tonumber(t[2]) / 1000000
local cutoff = now - window

redis.call('ZREMRANGEBYSCORE', key, '-inf', cutoff)
local used = redis.call('ZCARD', key)

if used >= limit then
  local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
  local retry = math.ceil(window - (now - tonumber(oldest[2])))
  if retry < 1 then retry = 1 end
  redis.call('PEXPIRE', key, math.ceil(window * 1000))
  return {0, 0, retry}
end

-- member must be unique per request: <now>:<random>
redis.call('ZADD', key, now, ARGV[4])
redis.call('PEXPIRE', key, math.ceil(window * 1000))
return {1, limit - used - 1, 0}
```

Guarantees: one round trip, atomic (no read-modify-write race between workers), expiry always set so
an abandoned key cannot leak memory, and the server clock is authoritative (`TIME`), avoiding skew
between workers.

### Reset and TTL semantics

- The window is a **sliding** window, not a fixed bucket: a client that stops sending is fully reset
  `window` seconds after its last accepted request.
- `PEXPIRE` is refreshed on every call, so an idle key disappears after `window` seconds.
- A process restart no longer resets the limit (the current in-process behaviour).

### Concurrency expectations

- N uvicorn workers share one store: the limit is the configured limit **globally**, not N × limit.
- Sorting-set timestamps use Redis `TIME`, so concurrent workers agree on ordering.
- The script is O(log n) per request with n ≤ limit; at 120/min that is trivial.
- If the same client hits several route families, they have separate keys (per-scope limits), which
  is the current behaviour too.

### Failure semantics — explicit

- **Fail-open** on store unavailability, with a warning log line and a metric
  (`ratelimit_backend_errors_total`). Rationale: this API's availability matters more than a
  best-effort abuse control, and the edge proxy (Caddy/nginx) remains the outer defence. This must be
  a documented, monitored choice, not a silent default.
- **Not** fail-open on a *script error* (a malformed script returning `nil`): that is a deployment
  bug, so it fails the request path closed (`500`) in tests and alerts in production.
- The decision must never block the event loop: use an async client (`redis.asyncio`) with a
  connect/command timeout (≈50 ms) shorter than the request budget, so a stalled store degrades to
  fail-open rather than to a hung request.
- No retries inside the request path (one attempt, then the documented fallback), to bound latency.

## Files modified

- `backend/app/core/middleware.py` — bounded bucket table only (no Redis code path).
- No new dependency, no Redis client, no configuration flag for a backend that does not exist.

## Tests executed

No Redis tests were run: there is no server. The in-process limiter's behaviour is covered by
`backend/tests/test_security.py` and the 11 tests in `test_phase17_1_proxy_trust.py` (threshold,
independent buckets, spoof resistance, `Retry-After`, bounded table).

The 7-test contract plan for the future implementation (unchanged from Phase 17, still not written
because the implementation does not exist):

1. `limit=3` → three allowed, fourth refused with `retry_after ∈ [1, 60]`.
2. Two independent clients have independent budgets.
3. Limit is shared across two concurrent middleware instances (simulated workers).
4. Concurrent burst of 50 requests at `limit=10` yields exactly 10 allowed (atomicity).
5. Idle key expires after `window` and the budget resets.
6. Store down → fail-open, one warning logged, request served.
7. Script error → fail-closed/500, no silent bypass.

## Exact results

Redis integration: **not implemented, not tested**. In-process limiter: 200/200/200/429 at limit 3
(Phase 17); 200→429 at limit 1 and 2 with independent buckets (Phase 17.1).

## Evidence

- `backend/app/core/middleware.py`
- `backend/tests/test_phase17_1_proxy_trust.py`, `backend/tests/test_security.py`
- `artifacts/phase_17_1/logs/pytest_backend.txt`
- `artifacts/phase_17_1/logs/infra_availability.txt` (no `redis-server`)

## Limitations

- Per-process state: the effective limit is multiplied by the worker count, and a restart resets it.
  This is a real production limitation, not a theoretical one.
- No Redis server, so neither the Lua script nor the failure path has been executed. The script above
  is a design, not tested code.
- Multi-tenant fairness is per client address only; there is no per-API-key quota.

## Remaining work

Add `redis.asyncio` behind a `RATE_LIMIT_BACKEND=memory|redis` setting, implement the script above,
write the 7 tests against a disposable local Redis, and load-test two workers to prove the global
limit.
