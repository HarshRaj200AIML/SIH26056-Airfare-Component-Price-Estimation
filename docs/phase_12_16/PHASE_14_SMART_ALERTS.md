# Phase 14 — Smart alerts

Status: **COMPLETE WITH LIMITATIONS** (in-app delivery works end to end; email and observed-fare
monitoring are deliberately inactive)

* Backend: `backend/app/services/alert_service.py`, `backend/app/services/notification.py`,
  `backend/app/schemas/alerts.py`, `backend/app/api/routes/alerts.py`.
* Frontend: `frontend/src/pages/AlertsPage.tsx` at `/alerts`.
* Tests: `backend/tests/test_phase14_alerts.py` (16).

## 1. What an alert is

A stored rule that is **evaluated on demand** (or by an optional poller) against a **model estimate**:

| `alert_type` | Fires when |
| --- | --- |
| `predicted_fare_below` | estimate ≤ `threshold_fare` |
| `predicted_fare_above` | estimate ≥ `threshold_fare` |
| `estimate_change` | the estimate moved by at least `tolerance_pct` since the last stored evaluation |
| `observed_fare_below` | an *observed* fare ≤ `threshold_fare` — requires a verified observation provider |

`observed_fare_below` returns `provider_inactive` and no notification, because this project has no live
price feed. A model estimate is never relabelled as an observed fare.

## 2. Lifecycle

`active → paused → active` (PATCH `status`), or `active → expired` when `expires_at` passes. Deletion
removes the alert and its notifications explicitly (child rows first — SQLite does not enforce the FK
cascade in this configuration).

A notification is delivered only when **all** of these hold: the alert is active, not expired, the
condition is met, and the cooldown window has elapsed since `last_notified_at` (`cooldown_minutes`,
default 360). A repeat inside the window is recorded as `duplicate_suppressed`/`skipped`, not queued.

Several triggering evaluations in a row do not accumulate: `consecutive_failures` counts evaluation
errors, and any evaluation error leaves the alert active with an incremented counter (it never silently
disables a rule).

## 3. Ownership

Alerts are scoped to `owner_key_for(request)`:

* with an API key: `sha256(api_key)` — the key itself is never stored;
* without one: the literal `local-single-tenant` scope.

This is **tenant scoping, not user identity**. The API documentation says so explicitly; there is no
account system behind the key, so two holders of the same key share one scope.

## 4. Delivery

`NotificationDispatcher` owns two providers:

* `InAppProvider` — available; writes a `fare_alert_notifications` row (`status = sent`) that
  `GET /api/v1/notifications` returns. This is the default channel and it was verified end to end
  (create → evaluate → notify → suppress duplicate → pause → resume → delete).
* `EmailProvider` — present as an interface, `available: false`. Without SMTP credentials the
  dispatcher records `status = skipped` with a reason instead of pretending to have sent anything.

`GET /api/v1/notifications` always returns `provider_status`, which the UI renders as "Data freshness &
providers" so the absence of email and live observations is visible, not hidden.

## 5. API

```
POST   /api/v1/alerts                     create
GET    /api/v1/alerts                     list (limit/offset/status)
GET    /api/v1/alerts/{alert_id}          read
PATCH  /api/v1/alerts/{alert_id}          update status / threshold / cooldown / name
DELETE /api/v1/alerts/{alert_id}          delete (and its notifications)
POST   /api/v1/alerts/{alert_id}/evaluate evaluate one alert now
GET    /api/v1/alerts/{alert_id}/events   stored evaluation history
POST   /api/v1/alerts/evaluate            evaluate every due alert
GET    /api/v1/notifications              inbox + provider status
```

Create body:

```json
{
  "name": "Delhi–Mumbai under 4k",
  "source_city": "Delhi",
  "destination_city": "Mumbai",
  "cabin": "Economy",
  "days_left": 15,
  "alert_type": "predicted_fare_below",
  "threshold_fare": 4000,
  "cooldown_minutes": 360,
  "channel": "in_app"
}
```

`estimate_change` uses `tolerance_pct` instead of `threshold_fare`; sending the wrong one is rejected.
Alerts require an API key (`require_api_key`), unlike the read-only endpoints of Phases 12, 13 and 15.

Evaluation response carries `estimated_fare`, `carrier`, `change_pct`, `message`, `event_id`,
`notification_id` and `notification_status`, so "did it fire and why" is answerable from one call.

## 6. Scheduler

`main.py` can start a poller thread (off by default, `alerts_poller_enabled`). It is not started in this
build and no claim is made that unattended monitoring runs: without the flag, evaluation happens when a
caller asks for it. That is deliberate — the project has no verified live fare source, so a background
job would mostly generate model-estimate notifications.

## 7. Frontend

`/alerts` creates alerts (type-aware threshold/tolerance inputs), lists them with status and last-check
time, and exposes Evaluate/Pause/Resume/Delete plus an "evaluate due alerts" sweep. The inbox below it
shows delivered and skipped notifications with their reason. A warning panel states that this is not
live price monitoring.

## 8. Security

* Mutations require the API key and are rate limited.
* Every query filters by the owner key derived from the credential — a client-supplied alert id cannot
  read another scope's alert (verified in tests).
* Thresholds are bounded (`> 0`, sane maxima) and enums validated; bodies are `extra="forbid"`.
* No secrets are stored in notifications; the API key is only ever hashed.

## 9. Limitations

1. Evidence is a model estimate from a 2022 corpus, not a live price; the UI and API say so.
2. Observed-fare alerts cannot fire until a verified observation provider exists.
3. Email is configured as an interface only; `available: false` and deliveries are `skipped`.
4. Ownership is a key hash or a single tenant — not a user account.
5. Cooldown suppresses repeats rather than queueing them; a suppressed event is visible in the inbox,
   but no retry is scheduled.
6. Without the optional poller, nothing is checked unless a caller asks.
