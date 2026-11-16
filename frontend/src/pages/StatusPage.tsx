import { Activity, RefreshCw, Server, ShieldCheck } from 'lucide-react'
import { useEffect } from 'react'

import { Alert } from '../components/ui/Alert'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card, CardHeader } from '../components/ui/Card'
import { Skeleton } from '../components/ui/Feedback'
import { PageHeader } from '../components/ui/PageHeader'
import { useAsync } from '../hooks/useAsync'
import { API_BASE_URL } from '../lib/api/client'
import { api } from '../lib/api/endpoints'

const POLL_MS = 15_000

/** Real paths exposed by the Phase 4 service (from its OpenAPI document). */
const ENDPOINTS = [
  { method: 'GET', path: '/health', purpose: 'Process health (always 200 while alive)' },
  { method: 'GET', path: '/ready', purpose: 'Readiness: model + database' },
  { method: 'POST', path: '/api/v1/predict', purpose: 'Fare estimate + conformal interval' },
  { method: 'POST', path: '/api/v1/predict/explain', purpose: 'SHAP attribution for one input' },
  { method: 'GET', path: '/api/v1/airlines', purpose: 'Supported carriers' },
  { method: 'GET', path: '/api/v1/routes', purpose: 'Directional routes (filterable)' },
  { method: 'GET', path: '/api/v1/cabins', purpose: 'Cabins + interval widths' },
  { method: 'GET', path: '/api/v1/stops', purpose: 'Stop categories' },
  { method: 'GET', path: '/api/v1/predictions', purpose: 'Paginated history (optional API key)' },
  { method: 'GET', path: '/api/v1/model-info', purpose: 'Model card' },
]

export default function StatusPage() {
  const health = useAsync((signal) => api.health({ signal }), [])
  const ready = useAsync((signal) => api.readiness({ signal }), [])

  // Light polling so the page reflects the service without a manual refresh.
  useEffect(() => {
    const timer = window.setInterval(() => {
      if (document.visibilityState === 'visible') {
        health.reload()
        ready.reload()
      }
    }, POLL_MS)
    return () => window.clearInterval(timer)
  }, [health.reload, ready.reload])

  const h = health.data
  const r = ready.data

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Operations"
        title="API & system status"
        description="Live view of the Phase 4 FastAPI service. Values are read from /health and /ready — nothing is mocked on this page."
        actions={
          <Button
            variant="secondary"
            onClick={() => {
              health.reload()
              ready.reload()
            }}
            loading={health.loading || ready.loading}
            icon={<RefreshCw className="size-4" aria-hidden="true" />}
          >
            Check now
          </Button>
        }
      />

      {health.loading && !h ? (
        <div className="grid gap-4 sm:grid-cols-2" aria-busy="true">
          <Skeleton className="h-44" />
          <Skeleton className="h-44" />
        </div>
      ) : null}

      {health.error ? (
        <Alert tone="danger" title="The API is unreachable" live>
          <p>{health.error.message}</p>
          <p className="mt-1 text-xs">
            Start the backend with{' '}
            <span className="font-mono">
              uvicorn backend.app.main:app --port 8000
            </span>{' '}
            and make sure {API_BASE_URL || 'the dev proxy target'} is reachable from this browser.
          </p>
        </Alert>
      ) : null}

      {h ? (
        <div className="grid gap-4 sm:grid-cols-2 [&>*]:min-w-0">
          <Card>
            <CardHeader
              title="Service health"
              description={h.service}
              icon={<Activity className="size-4.5" aria-hidden="true" />}
              actions={
                <Badge tone={h.status === 'ok' ? 'success' : 'warn'}>{h.status}</Badge>
              }
            />
            <dl className="card-pad space-y-3 pt-4 text-sm">
              <Row label="API version" value={h.version} />
              <Row label="Environment" value={h.environment} />
              <Row label="Uptime" value={`${Math.floor(h.uptime_seconds / 60)} min ${Math.round(h.uptime_seconds % 60)} s`} />
              <Row label="Readiness" value={r ? (r.ready ? 'ready' : 'not ready') : '—'} />
            </dl>
          </Card>

          <Card>
            <CardHeader
              title="Model"
              description="Loaded once at startup and reused for every request."
              icon={<Server className="size-4.5" aria-hidden="true" />}
              actions={
                <Badge tone={h.model.loaded ? 'success' : 'danger'}>
                  {h.model.loaded ? 'loaded' : 'unavailable'}
                </Badge>
              }
            />
            <dl className="card-pad space-y-3 pt-4 text-sm">
              <Row label="Name" value={h.model.name ?? '—'} />
              <Row label="Version" value={h.model.version ?? '—'} />
              <Row label="Version match" value={h.model.version_match ? 'yes' : 'no'} />
              <Row
                label="Load time"
                value={h.model.load_seconds ? `${h.model.load_seconds.toFixed(2)} s` : '—'}
              />
              <Row label="Conformal intervals" value={h.model.conformal_intervals ? 'enabled' : 'disabled'} />
              {h.model.error ? <Row label="Error" value={h.model.error} /> : null}
            </dl>
          </Card>

          <Card>
            <CardHeader
              title="Database"
              description="Prediction history storage."
              icon={<ShieldCheck className="size-4.5" aria-hidden="true" />}
              actions={
                <Badge tone={h.database.status === 'ok' ? 'success' : 'warn'}>
                  {h.database.status ?? 'unknown'}
                </Badge>
              }
            />
            <dl className="card-pad space-y-3 pt-4 text-sm">
              <Row label="Dialect" value={h.database.dialect ?? '—'} />
              <Row
                label="Latency"
                value={h.database.latency_ms !== undefined ? `${h.database.latency_ms.toFixed(2)} ms` : '—'}
              />
              <Row label="Required for readiness" value={h.database.required ? 'yes' : 'no'} />
            </dl>
          </Card>

          <Card>
            <CardHeader title="Readiness checks" description="/ready fails with 503 when a dependency is down." />
            <div className="card-pad pt-4">
              {r ? (
                <>
                  <Badge tone={r.ready ? 'success' : 'danger'}>{r.ready ? 'ready' : 'not ready'}</Badge>
                  <p className="mt-2 text-[13px] text-ink-700">{r.message}</p>
                  <ul className="mt-3 space-y-1.5">
                    {Object.entries(r.checks).map(([name, value]) => (
                      <li key={name} className="flex items-start justify-between gap-3 text-xs">
                        <span className="min-w-0 font-mono break-words text-ink-500">{name}</span>
                        <span className="max-w-[60%] text-right break-words text-ink-700">
                          {typeof value === 'object' ? JSON.stringify(value) : String(value)}
                        </span>
                      </li>
                    ))}
                  </ul>
                </>
              ) : (
                <p className="text-sm text-ink-500">
                  {ready.loading ? 'Checking…' : ready.error?.message ?? 'No readiness data.'}
                </p>
              )}
            </div>
          </Card>
        </div>
      ) : null}

      <Card>
        <CardHeader
          title="Endpoint map"
          description="Paths served by this deployment. Full schemas live in the OpenAPI document."
          actions={
            <a
              href="/openapi.json"
              target="_blank"
              rel="noreferrer"
              className="text-xs font-semibold text-brand-700 hover:text-brand-800"
            >
              OpenAPI JSON
            </a>
          }
        />
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[560px] border-collapse text-sm">
            <caption className="sr-only">Endpoints exposed by the backend</caption>
            <thead>
              <tr className="border-y border-line bg-canvas/60">
                <th scope="col" className="table-head">Method</th>
                <th scope="col" className="table-head">Path</th>
                <th scope="col" className="table-head">Purpose</th>
              </tr>
            </thead>
            <tbody>
              {ENDPOINTS.map((endpoint) => (
                <tr key={`${endpoint.method}-${endpoint.path}`} className="border-b border-line/70 last:border-0">
                  <td className="table-cell">
                    <span className="rounded-md bg-brand-50 px-2 py-0.5 font-mono text-[11px] font-semibold text-brand-700">
                      {endpoint.method}
                    </span>
                  </td>
                  <td className="table-cell font-mono text-xs text-ink-900">{endpoint.path}</td>
                  <td className="table-cell text-[13px] text-ink-500">{endpoint.purpose}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-4">
      <dt className="text-[13px] text-ink-500">{label}</dt>
      <dd className="max-w-[60%] truncate text-right text-[13px] font-medium text-ink-900" title={value}>
        {value}
      </dd>
    </div>
  )
}
