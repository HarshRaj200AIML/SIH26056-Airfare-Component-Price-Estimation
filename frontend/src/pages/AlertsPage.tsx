import { BellRing, Mail, Pause, Play, RefreshCw, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'

import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { Card, CardHeader } from '../components/ui/Card'
import { SelectField, TextField } from '../components/ui/Field'
import { EmptyState, Skeleton } from '../components/ui/Feedback'
import { PageGrid, PageHeader } from '../components/ui/PageHeader'
import { useCatalogs } from '../hooks/useCatalogs'
import { ApiError } from '../lib/api/client'
import { api } from '../lib/api/endpoints'
import type { AlertRecord, AlertType, EvaluateAllResponse, NotificationsList } from '../lib/api/types'
import { formatDateTime, formatINR, formatNumber, formatRelative } from '../lib/format'

const TYPE_OPTIONS: { value: AlertType; label: string }[] = [
  { value: 'predicted_fare_below', label: 'Model estimate at or below a threshold' },
  { value: 'predicted_fare_above', label: 'Model estimate at or above a threshold' },
  { value: 'estimate_change', label: 'Model estimate moves by a tolerance' },
  { value: 'observed_fare_below', label: 'Observed fare at or below a threshold (inactive)' },
]

const TYPE_COPY: Record<string, string> = {
  predicted_fare_below: 'model estimate ≤ threshold',
  predicted_fare_above: 'model estimate ≥ threshold',
  estimate_change: 'estimate change ≥ tolerance',
  observed_fare_below: 'observed fare ≤ threshold',
}

const STATUS_TONE: Record<string, string> = {
  active: 'bg-success-50 text-success-700 border-success-600/20',
  paused: 'bg-warn-50 text-warn-700 border-warn-600/20',
  expired: 'bg-canvas text-ink-500 border-line-strong',
}

export default function AlertsPage() {
  const catalogs = useCatalogs()
  const [airline, setAirline] = useState('')
  const [source, setSource] = useState('')
  const [destination, setDestination] = useState('')
  const [cabin, setCabin] = useState('Economy')
  const [daysLeft, setDaysLeft] = useState('15')
  const [alertType, setAlertType] = useState<AlertType>('predicted_fare_below')
  const [threshold, setThreshold] = useState('4000')
  const [tolerance, setTolerance] = useState('5')
  const [cooldown, setCooldown] = useState('360')
  const [channel, setChannel] = useState<'in_app' | 'email'>('in_app')
  const [name, setName] = useState('')
  const [alerts, setAlerts] = useState<AlertRecord[] | null>(null)
  const [notifications, setNotifications] = useState<NotificationsList | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [sweep, setSweep] = useState<EvaluateAllResponse | null>(null)

  async function refresh() {
    try {
      const [list, notes] = await Promise.all([api.alerts(), api.notifications()])
      setAlerts(list.items)
      setNotifications(notes)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : null)
    }
  }

  useEffect(() => {
    void refresh()
  }, [])

  async function create(event: React.FormEvent) {
    event.preventDefault()
    setError(null)
    setMessage(null)
    if (!source || !destination) {
      setError(new ApiError({ message: 'Choose an origin and a destination.', code: 'MISSING_INPUT', status: 0 }))
      return
    }
    setBusy(true)
    try {
      const created = await api.createAlert({
        name: name.trim() || undefined,
        source_city: source,
        destination_city: destination,
        cabin,
        days_left: Number(daysLeft),
        airline: airline || null,
        stops: 'zero',
        alert_type: alertType,
        threshold_fare: alertType === 'estimate_change' ? null : Number(threshold),
        tolerance_pct: alertType === 'estimate_change' ? Number(tolerance) : null,
        cooldown_minutes: Number(cooldown),
        channel,
      })
      setMessage(`Alert ${created.alert_id.slice(0, 8)} created.`)
      await refresh()
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : null)
    } finally {
      setBusy(false)
    }
  }

  async function act(alertId: string, action: 'pause' | 'resume' | 'evaluate' | 'delete') {
    setError(null)
    setMessage(null)
    try {
      if (action === 'delete') await api.deleteAlert(alertId)
      else if (action === 'evaluate') {
        const outcome = await api.evaluateAlert(alertId)
        setMessage(`${outcome.status.replace(/_/g, ' ')} — ${outcome.message}`)
      } else await api.updateAlert(alertId, { status: action === 'pause' ? 'paused' : 'active' })
      await refresh()
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : null)
    }
  }

  async function evaluateAll() {
    setError(null)
    try {
      const outcome = await api.evaluateAllAlerts()
      setSweep(outcome)
      setMessage(
        `Evaluated ${outcome.evaluated} · triggered ${outcome.triggered} · notifications sent ${outcome.notifications_sent}`,
      )
      await refresh()
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : null)
    }
  }

  const liveObservation = notifications?.provider_status.live_observation_source
  const emailProvider = notifications?.provider_status.providers.find((item) => item.provider === 'email')

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Phase 14 · Smart alerts"
        title="Price alerts"
        description="Alerts are owner-scoped and evaluated against model estimates. Observed-fare alerts stay inactive until a verified observation provider exists — a model estimate is never passed off as a live price."
      />

      <PageGrid>
        <Card>
          <CardHeader
            title="Create an alert"
            description="Thresholds apply to the model estimate unless the type says otherwise."
            icon={<BellRing className="size-4.5" aria-hidden="true" />}
          />
          <div className="card-pad pt-5">
            {catalogs.loading ? (
              <Skeleton className="h-[240px]" />
            ) : (
              <form onSubmit={create} className="space-y-5">
                {error ? (
                  <Alert tone="danger" title="The alert could not be saved" live>
                    {error.message}
                  </Alert>
                ) : null}
                {message ? (
                  <Alert tone="info" live>
                    {message}
                  </Alert>
                ) : null}

                <div className="grid gap-4 sm:grid-cols-2">
                  <TextField
                    label="Label (optional)"
                    placeholder="Delhi–Mumbai under 4k"
                    value={name}
                    onChange={(event) => setName(event.target.value)}
                  />
                  <SelectField
                    label="Alert type"
                    options={TYPE_OPTIONS}
                    value={alertType}
                    onChange={(event) => setAlertType(event.target.value as AlertType)}
                  />
                  <SelectField
                    label="Origin"
                    required
                    placeholder="Select origin"
                    options={catalogs.data.cities.map((value) => ({ value, label: value }))}
                    value={source}
                    onChange={(event) => setSource(event.target.value)}
                  />
                  <SelectField
                    label="Destination"
                    required
                    placeholder="Select destination"
                    options={catalogs.data.cities.map((value) => ({ value, label: value }))}
                    value={destination}
                    onChange={(event) => setDestination(event.target.value)}
                  />
                  <SelectField
                    label="Cabin"
                    options={catalogs.data.cabins.map((item) => ({ value: item.cabin, label: item.cabin }))}
                    value={cabin}
                    onChange={(event) => setCabin(event.target.value)}
                  />
                  <SelectField
                    label="Carrier"
                    options={[
                      { value: '', label: 'Cheapest of all trained carriers' },
                      ...catalogs.data.airlines.map((value) => ({ value, label: value })),
                    ]}
                    value={airline}
                    onChange={(event) => setAirline(event.target.value)}
                  />
                  <TextField
                    label="Days before departure"
                    type="number"
                    min={1}
                    max={49}
                    value={daysLeft}
                    onChange={(event) => setDaysLeft(event.target.value)}
                  />
                  {alertType === 'estimate_change' ? (
                    <TextField
                      label="Tolerance (%)"
                      type="number"
                      min={0.1}
                      step="0.1"
                      value={tolerance}
                      onChange={(event) => setTolerance(event.target.value)}
                    />
                  ) : (
                    <TextField
                      label="Threshold (INR)"
                      type="number"
                      min={1}
                      step="1"
                      value={threshold}
                      onChange={(event) => setThreshold(event.target.value)}
                    />
                  )}
                  <TextField
                    label="Cooldown (minutes)"
                    type="number"
                    min={0}
                    step="15"
                    value={cooldown}
                    onChange={(event) => setCooldown(event.target.value)}
                    hint="A second notification inside this window is suppressed, not queued."
                  />
                  <SelectField
                    label="Channel"
                    options={[
                      { value: 'in_app', label: 'In-app (always available)' },
                      { value: 'email', label: 'Email (not configured)' },
                    ]}
                    value={channel}
                    onChange={(event) => setChannel(event.target.value as 'in_app' | 'email')}
                  />
                </div>

                <div className="flex flex-col-reverse gap-2 border-t border-line pt-5 sm:flex-row sm:items-center sm:justify-between">
                  <Button variant="ghost" size="sm" onClick={() => void evaluateAll()} icon={<RefreshCw className="size-3.5" aria-hidden="true" />}>
                    Evaluate due alerts
                  </Button>
                  <Button type="submit" loading={busy}>
                    {busy ? 'Creating…' : 'Create alert'}
                  </Button>
                </div>
              </form>
            )}
          </div>
        </Card>

        <aside className="space-y-4">
          <Card className="card-pad">
            <h2 className="text-sm font-semibold text-ink-900">Data freshness & providers</h2>
            <ul className="mt-3 space-y-2 text-[12px] leading-relaxed text-ink-500">
              <li>
                <span className="font-medium text-ink-700">In-app:</span>{' '}
                {notifications?.provider_status.providers.find((item) => item.provider === 'in_app')?.available
                  ? 'available'
                  : 'unknown'}
              </li>
              <li>
                <span className="font-medium text-ink-700">Email:</span>{' '}
                {emailProvider?.available ? 'available' : 'inactive (no SMTP transport configured)'}
              </li>
              <li>
                <span className="font-medium text-ink-700">Live observations:</span>{' '}
                {liveObservation?.available ? 'available' : 'unavailable'}
              </li>
            </ul>
            <p className="mt-3 text-[11px] leading-relaxed text-ink-400">
              {liveObservation?.note ??
                'No verified observation provider is configured, so observed-fare alerts cannot fire.'}
            </p>
          </Card>

          <Alert tone="warn" title="No live price monitoring">
            This service does not watch airline websites. Alert evidence is a model estimate from a
            2022 corpus, and every evaluation is stamped with its basis.
          </Alert>

          {sweep ? (
            <Card className="card-pad">
              <h2 className="text-sm font-semibold text-ink-900">Last sweep</h2>
              <p className="mt-2 text-[13px] text-ink-700">
                {formatNumber(sweep.evaluated)} evaluated · {sweep.triggered} triggered ·{' '}
                {sweep.notifications_sent} sent · {sweep.notifications_skipped} skipped
              </p>
            </Card>
          ) : null}
        </aside>
      </PageGrid>

      <Card>
        <CardHeader title="Your alerts" description="Ownership is scoped to the presented API key." />
        <div className="card-pad pt-4">
          {!alerts ? (
            <Skeleton className="h-24" />
          ) : alerts.length === 0 ? (
            <EmptyState
              title="No alerts yet"
              description="Create one above. A model-estimate alert works without any external provider."
              icon={<BellRing className="size-5" aria-hidden="true" />}
            />
          ) : (
            <ul className="divide-y divide-line">
              {alerts.map((alert) => (
                <li key={alert.alert_id} className="py-3">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-[13px] font-medium text-ink-900">
                        {alert.name ?? `${alert.source_city} → ${alert.destination_city}`}
                      </p>
                      <p className="mt-0.5 font-mono text-[11px] text-ink-500">
                        {alert.source_city} → {alert.destination_city} · {alert.airline ?? 'cheapest carrier'} ·{' '}
                        {alert.cabin} · {TYPE_COPY[alert.alert_type] ?? alert.alert_type}
                      </p>
                      <p className="mt-1 text-[11px] text-ink-400">
                        {alert.threshold_fare !== null
                          ? `threshold ${formatINR(alert.threshold_fare)}`
                          : `tolerance ${alert.tolerance_pct ?? 0}%`}{' '}
                        · cooldown {alert.cooldown_minutes} min ·{' '}
                        {alert.last_checked_at
                          ? `checked ${formatRelative(alert.last_checked_at)}`
                          : 'never checked'}{' '}
                        · failures {alert.consecutive_failures}
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className={`rounded-full border px-2 py-0.5 text-[11px] ${STATUS_TONE[alert.status]}`}>
                        {alert.status}
                      </span>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => void act(alert.alert_id, alert.status === 'active' ? 'pause' : 'resume')}
                        icon={
                          alert.status === 'active' ? (
                            <Pause className="size-3.5" aria-hidden="true" />
                          ) : (
                            <Play className="size-3.5" aria-hidden="true" />
                          )
                        }
                      >
                        {alert.status === 'active' ? 'Pause' : 'Resume'}
                      </Button>
                      <Button variant="secondary" size="sm" onClick={() => void act(alert.alert_id, 'evaluate')}>
                        Evaluate
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => void act(alert.alert_id, 'delete')}
                        aria-label={`Delete alert ${alert.alert_id}`}
                        icon={<Trash2 className="size-3.5" aria-hidden="true" />}
                      >
                        Delete
                      </Button>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </Card>

      <Card>
        <CardHeader
          title="Notifications"
          description="Only what was actually delivered is marked sent; inactive providers are recorded as skipped."
          icon={<Mail className="size-4.5" aria-hidden="true" />}
        />
        <div className="card-pad pt-4">
          {!notifications ? (
            <Skeleton className="h-20" />
          ) : notifications.items.length === 0 ? (
            <p className="text-[13px] text-ink-500">No notifications yet.</p>
          ) : (
            <ul className="divide-y divide-line">
              {notifications.items.map((item) => (
                <li key={item.notification_id} className="py-3">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-[13px] font-medium text-ink-900">{item.title}</p>
                      <p className="mt-0.5 text-[12px] leading-relaxed text-ink-600">{item.body}</p>
                      <p className="mt-1 font-mono text-[11px] text-ink-400">
                        {item.channel} · {item.detail ?? '—'} · {formatDateTime(item.created_at)}
                      </p>
                    </div>
                    <span className="rounded-full border border-line-strong px-2 py-0.5 text-[11px] text-ink-600">
                      {item.status}
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </Card>
    </div>
  )
}
