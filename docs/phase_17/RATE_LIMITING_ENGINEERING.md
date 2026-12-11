# Phase 17 — Rate Limiting Engineering (Redis-ready design)

## Scope

The existing in-process sliding-window limiter, the storage/interface split needed for a shared store,
and what can be verified without Redis on this machine.

## Baseline

```text
RateLimitMiddleware  (backend/app/core/middleware.py)
  window        : 60 s, sliding
  storage       : dict[str, deque[float]] in process memory
  key           : request.client.host
  protected     : /api/v1/predict, /advice, /fare-calendar,
                  /routes/optimize, /anomalies/detect,
                  /eco/estimate, /eco/compare
  config        : RATE_LIMIT_PER_MINUTE (default 120, 0 disables)
  response      : 429 + Retry-After + {error:{code:"RATE_LIMITED", details:{...}}}
```

Verified behaviour (isolated instance on port 8013 with `RATE_LIMIT_PER_MINUTE=3`):

| Request | Result |
|---|---|
| `POST /api/v1/predict` × 3 | 200, 200, 200 |
| `POST /api/v1/predict` #4 | **429** with `Retry-After` |
| `GET /api/v1/predictions` | **429** — the `/predict` prefix also matches `/predictions` |

The default limit was also hit during the Phase 17 concurrency benchmark: 24 concurrent predictions
produced 23 × 200 and 1 × 429, which is the limiter working as configured, not an error.

## Finding

State is per process. With `uvicorn --workers N`, each worker keeps its own deque, so the effective
limit is `N × RATE_LIMIT_PER_MINUTE`. Inside Docker the container also receives the *proxy* address as
`request.client.host` unless `--forwarded-allow-ips` is widened, which collapses every external client
into one bucket. Both facts are recorded in `FUTURE_DEPLOYMENT_READINESS.md`; neither is a regression
introduced by this phase.

## Design (documented, **not implemented**)

The rule for this phase is "no incomplete framework", so no Redis code was shipped. What follows is the
interface and the exact contract a future implementation must satisfy.

```python
# backend/app/core/ratelimit.py  (future file — does NOT exist yet)

class RateLimitStore(Protocol):
    async def hit(self, key: str, window_seconds: int) -> tuple[int, int]:
        """Record one hit. Return (count_in_window, retry_after_seconds). Atomic."""

class InProcessStore:      # current dict-of-deques behaviour, preserved for development
    ...
class RedisStore:          # shared store, used only when REDIS_URL is set
    ...
```

### Atomic counting on Redis

One round trip, one key, no read-modify-write window:

```lua
-- KEYS[1] = rl:{scope}:{client}   ARGV[1] = window_seconds
local n = redis.call('INCR', KEYS[1])
if n == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
local ttl = redis.call('TTL', KEYS[1])
return {n, ttl}
```

Fixed-window counting is cheaper than the sliding deque and is the accepted trade-off for a shared
store; the sliding window stays in the in-process implementation so local behaviour does not change.

### Contract rules

1. **Policy vs storage split.** The middleware keeps deciding *which paths* and *what limit*; the store
   only counts. No policy constant lives inside the store.
2. **Key isolation.** Keys are namespaced `rl:{route_group}:{client_id}` so two deployments sharing one
   Redis instance cannot collide.
3. **Failure mode.** If the store is unreachable, the limiter **fails open with a warning log** and a
   metric (`rate_limit_degraded`). Rationale: a rate limiter is a protection, not an authorization
   gate; failing closed would turn a Redis outage into a full API outage. This must be an explicit
   setting (`RATE_LIMIT_FAIL_OPEN=true|false`), defaulted to true.
4. **Timeouts.** 50 ms connect / 50 ms command, with one retry. A slow Redis must not add latency to
   every request.
5. **No public exposure.** Redis stays on the private Compose network, no published port, password set,
   `protected-mode yes`.
6. **Optional.** `REDIS_URL` absent → `InProcessStore`; the application must start without Redis. Redis
   must never be a hard startup dependency.
7. **Headers.** `Retry-After` and the 429 envelope stay exactly as they are, so clients do not change.

## Why nothing was implemented this phase

- `redis-server` / `redis-cli` are absent, the `redis` Python package is not installed, and no container
  runtime exists, so **distributed behaviour cannot be tested**. Shipping an untested Redis path would
  violate both "never claim distributed rate limiting from an in-process test" and "no fake readiness".
- The in-process implementation is correct for what it claims: one process, one limit.

## Required test plan for the future implementation

| Test | Expectation |
|---|---|
| Same client, two app instances, shared store, limit 5 | 6th request across the pair → 429 |
| Expiry | after the window elapses, the next request → 200 |
| 100 concurrent hits at limit 50 | exactly 50 × 200 and 50 × 429 (atomicity) |
| Redis stopped mid-run | requests still 200, one `rate_limit_degraded` warning, no 5xx |
| Redis restarted | counting resumes; no double count from the outage window |
| `REDIS_URL` unset | app starts, in-process limiter active |
| Key isolation | two namespaces do not consume each other's budget |

## Tests executed in Phase 17

| Command | Result |
|---|---|
| Isolated API on 8013, `RATE_LIMIT_PER_MINUTE=3`, 4 predictions | 200, 200, 200, **429** (exit 0) |
| Same instance, `GET /predictions` | **429** (prefix overlap, documented) |
| Benchmark concurrency (8 clients × 3) | 23 × 200, 1 × 429, 22.65 req/s wall |

Evidence: `artifacts/phase_17/logs/auth_ratelimit_probe.txt`,
`artifacts/phase_17/logs/ratelimit_count_probe.txt`, `artifacts/phase_17/logs/bench_phase17.txt`.

## Limitations

- Distributed limiting: **not implemented, not tested, not claimed**.
- No Redis latency or throughput numbers exist.
- The prefix overlap means history shares the prediction bucket; harmless but imprecise.

## Remaining work

Implement `RateLimitStore` + `RedisStore` behind `REDIS_URL`, wire the failure-mode setting, then run the
seven-test plan above against two API instances and one Redis container.
