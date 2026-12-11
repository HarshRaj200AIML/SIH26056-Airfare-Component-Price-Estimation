# Provider and alert readiness (Phase G)

Date: 2026-11-24. Evidence: live `GET /api/v1/notifications` against the running API
(`127.0.0.1:8011`), the alert lifecycle exercised by the Playwright suite, and code inspection of
`backend/app/services/notification.py` / `alert_service.py`.

## 1. Live provider status (verbatim from the API)

```json
"provider_status": {
  "providers": [
    {"provider": "in_app", "available": true,  "requires_credentials": false,
     "note": "Stored in-app; read through GET /api/v1/notifications."},
    {"provider": "email",  "available": false, "configured": false, "requires_credentials": true,
     "note": "Email delivery is inactive in this build. Set ALERT_EMAIL_ENABLED and ALERT_EMAIL_FROM
              and wire an SMTP transport before enabling it; until then only in-app notifications are delivered."}
  ],
  "default_channel": "in_app",
  "live_observation_source": {
    "available": false,
    "note": "No verified fare-observation provider is configured. Observed-fare alerts stay inactive;
             only model-estimate alerts can trigger."
  }
}
```

The UI renders exactly this: the alerts page shows "No verified observation provider is configured, so
observed-fare alerts cannot fire." and an email row marked inactive. No credential is invented, no
delivery is reported as `sent` when it was skipped.

## 2. Alert engine, as built

| Capability | State | Evidence |
| --- | --- | --- |
| Model-estimate thresholds (`below`, `above`) | **working** | E2E created, evaluated, paused, resumed and deleted an alert; notification row `channel=in_app, status=sent` with `Model estimate ₹5,999.61 is at or below the ₹7,000.00 threshold.` |
| Observed-fare thresholds (`observed_fare_below/above`) | **inactive by design** | provider status above; the route description states a model estimate is never used to fire an observation alert |
| In-app delivery | **working** | notification persisted and read back through the API |
| Email delivery | **not implemented beyond the interface** | `EmailProvider.available` is `False` unless `ALERT_EMAIL_ENABLED` **and** `ALERT_EMAIL_FROM` are set, and even then `send()` returns `skipped` until an SMTP transport is wired |
| Scheduler | opt-in (`ALERTS_SCHEDULER_ENABLED=false`), in-process thread, one cycle per `ALERTS_POLL_SECONDS` (900 s), bounded by `ALERTS_MAX_PER_CYCLE` (50); failures stop after `ALERTS_MAX_FAILURES` (5) | `backend/app/main.py:160` |
| Evaluation history | `GET /api/v1/alerts/{id}/events`, dedup key per alert/type/rounded-estimate/day, cooldown 360 min | `alert_service.py` |
| Ownership | hash of the presented `X-API-Key` (`LOCAL_OWNER` when no key); **not** a user account | `owner_key_for` |

## 3. What could not be verified, and why

* **A real fare observation provider.** None is licensed or configured; there is no outbound fare API
  call anywhere in the codebase, by design. Firing an "observed fare" alert would require inventing a
  price, which the project forbids.
* **SMTP delivery.** No host, port, user or password exists in this environment. Sending email would
  require credentials and would also be a live external side effect.
* **Scheduler under load.** The poller is off in the running dev service; enabling it would evaluate
  alerts on a timer against the dev DB and is not needed to prove the logic, which the unit suite
  covers.
* **Multi-worker scheduling safety.** With more than one uvicorn worker the poller must run in at most
  one process; the config is documented but not tested here (single worker only).

## 4. Operator checklist to activate email (not performed)

1. Provide an SMTP relay (host, port, TLS mode, credentials) — these are secrets and must not be
   committed.
2. Set `ALERT_EMAIL_ENABLED=true` and `ALERT_EMAIL_FROM=<verified sender>`.
3. Implement the actual transport inside `EmailProvider.send()` (currently returns `skipped`).
4. Add a delivery test with a real mailbox; assert `status=sent` only after the relay accepts the
   message.
5. Keep `in_app` as the default channel so alerts still work when email fails.

Observed-fare alerts additionally require a licensed fare-observation source plus its terms of use;
that is a product/legal decision, not a code toggle.

## 5. API note found during probing

`GET /api/v1/alerts/notifications` returns `404 NO_ALERT` because `/alerts/{alert_id}` is declared
before any literal `/alerts/...` subpath. The correct, documented path is `/api/v1/notifications`
(used by the frontend and the E2E suite). No behaviour was changed; this is recorded so the next
engineer does not mistake the 404 for a broken provider panel.
