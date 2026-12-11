import { http, HttpResponse } from 'msw'
import { setupServer } from 'msw/node'

import {
  airlinesResponse,
  cabinsResponse,
  explanationResponse,
  healthResponse,
  historyResponse,
  modelInfoResponse,
  predictionResponse,
  routesResponse,
  stopsResponse,
} from './fixtures'
import {
  explanationAnswerResponse,
  predictionExplanationResponse,
} from './fixturesPhase19'
import {
  phase26Airlines,
  phase26Cabins,
  phase26Distribution,
  phase26Experiments,
  phase26Limitations,
  phase26Overview,
  phase26Research,
  phase26Routes,
  phase26Windows,
} from './fixturesPhase26'
import {
  phase21Airlines,
  phase21Cabins,
  phase21Comparison,
  phase21Experiments,
  phase21Limitations,
  phase21Models,
  phase21Overview,
  phase21Residuals,
  phase21Routes,
} from './fixturesPhase21'
import {
  batchErrors,
  batchLimits,
  batchResults,
  batchSummary,
  batchUpload,
} from './fixturesPhase18'
import {
  phase23History,
  phase23Import,
  phase23Jobs,
  phase23Observations,
  phase23Preview,
  phase23Providers,
  phase23Quality,
} from './fixturesPhase23'
import {
  phase25Calibration,
  phase25OodStatus,
  phase25Overview,
  phase25RouteDetail,
  phase25Routes,
} from './fixturesPhase25'
import {
  phase24Comparison,
  phase24Leaderboard,
  phase24Overview,
  phase24Segments,
} from './fixturesPhase24'
import {
  alertsList,
  alternativesResponse,
  anomalyHistory,
  anomalyResponse,
  anomalySummary,
  ecoComparison,
  ecoEstimate,
  ecoMethodology,
  notificationsList,
  optimizeResponse,
} from './fixturesPhase12'

/** Default network doubles: the recorded Phase 4 payloads, served on the real paths. */
export const handlers = [
  http.get('/health', () => HttpResponse.json(healthResponse)),
  http.get('/ready', () =>
    HttpResponse.json({
      ready: true,
      checks: { model: 'ready', database: 'ok' },
      message: 'Service is ready to serve predictions.',
    }),
  ),
  http.get('/api/v1/airlines', () => HttpResponse.json(airlinesResponse)),
  http.get('/api/v1/routes', () => HttpResponse.json(routesResponse)),
  http.get('/api/v1/cabins', () => HttpResponse.json(cabinsResponse)),
  http.get('/api/v1/stops', () => HttpResponse.json(stopsResponse)),
  http.get('/api/v1/model-info', () => HttpResponse.json(modelInfoResponse)),
  http.get('/api/v1/model-evaluation/overview', () => HttpResponse.json(phase21Overview)),
  http.get('/api/v1/model-evaluation/models', () => HttpResponse.json(phase21Models)),
  http.get('/api/v1/model-evaluation/comparison', () => HttpResponse.json(phase21Comparison)),
  http.get('/api/v1/model-evaluation/routes', ({ request }) => {
    const url = new URL(request.url)
    return HttpResponse.json({
      ...phase21Routes,
      limit: Number(url.searchParams.get('limit') ?? phase21Routes.limit),
      offset: Number(url.searchParams.get('offset') ?? phase21Routes.offset),
    })
  }),
  http.get('/api/v1/model-evaluation/airlines', () => HttpResponse.json(phase21Airlines)),
  http.get('/api/v1/model-evaluation/cabins', () => HttpResponse.json(phase21Cabins)),
  http.get('/api/v1/model-evaluation/residuals', () => HttpResponse.json(phase21Residuals)),
  http.get('/api/v1/model-evaluation/experiments', () => HttpResponse.json(phase21Experiments)),
  http.get('/api/v1/model-evaluation/limitations', () => HttpResponse.json(phase21Limitations)),
  http.post('/api/v1/predict', () => HttpResponse.json(predictionResponse)),
  http.post('/api/v1/predict/explain', () => HttpResponse.json(explanationResponse)),
  http.post('/api/v1/explanations/predict', () =>
    HttpResponse.json(predictionExplanationResponse),
  ),
  http.post('/api/v1/explanations/ask', () => HttpResponse.json(explanationAnswerResponse)),
  http.get('/api/v1/predictions', () => HttpResponse.json(historyResponse)),
  http.post('/api/v1/routes/optimize', () => HttpResponse.json(optimizeResponse)),
  http.get('/api/v1/routes/alternatives', () => HttpResponse.json(alternativesResponse)),
  http.post('/api/v1/anomalies/detect', () => HttpResponse.json(anomalyResponse)),
  http.get('/api/v1/anomalies/history', () => HttpResponse.json(anomalyHistory)),
  http.get('/api/v1/anomalies/summary', () => HttpResponse.json(anomalySummary)),
  http.get('/api/v1/alerts', () => HttpResponse.json(alertsList)),
  http.post('/api/v1/alerts', () => HttpResponse.json(alertsList.items[0], { status: 201 })),
  http.get('/api/v1/notifications', () => HttpResponse.json(notificationsList)),
  http.post('/api/v1/eco/estimate', () => HttpResponse.json(ecoEstimate)),
  http.post('/api/v1/eco/compare', () => HttpResponse.json(ecoComparison)),
  http.get('/api/v1/eco/methodology', () => HttpResponse.json(ecoMethodology)),
  http.get('/api/v1/batch-predictions/limits', () => HttpResponse.json(batchLimits)),
  http.get(
    '/api/v1/batch-predictions/template',
    () =>
      new HttpResponse('airline,source_city,destination_city,duration,stops,days_left,cabin\n', {
        headers: { 'Content-Type': 'text/csv' },
      }),
  ),
  http.post('/api/v1/batch-predictions/upload', () =>
    HttpResponse.json(batchUpload, { status: 201 }),
  ),
  http.post('/api/v1/batch-predictions/:jobId/validate', () =>
    HttpResponse.json(batchUpload),
  ),
  http.post('/api/v1/batch-predictions/:jobId/predict', () => HttpResponse.json(batchSummary)),
  http.get('/api/v1/batch-predictions/:jobId/results', () => HttpResponse.json(batchResults)),
  http.get('/api/v1/batch-predictions/:jobId/errors', () => HttpResponse.json(batchErrors)),
  http.get('/api/v1/batch-predictions/:jobId/download/:format', () =>
    new HttpResponse('row_number\n', { headers: { 'Content-Type': 'text/csv' } }),
  ),
  http.delete('/api/v1/batch-predictions/:jobId', () => new HttpResponse(null, { status: 204 })),
  /* --------------------------------------------------- Phase 23 data intelligence */
  http.get('/api/v1/reliability/overview', () => HttpResponse.json(phase25Overview)),
  http.get('/api/v1/temporal-intelligence/overview', () => HttpResponse.json(phase26Overview)),
  http.get('/api/v1/temporal-intelligence/fare-distribution', ({ request }) => {
    const cabin = new URL(request.url).searchParams.get('cabin')
    if (!cabin) return HttpResponse.json(phase26Distribution)
    const match = phase26Distribution.by_cabin.find(
      (row) => row.cabin?.toLowerCase() === cabin.toLowerCase(),
    )
    if (!match) {
      return HttpResponse.json({ detail: 'Unknown value' }, { status: 404 })
    }
    return HttpResponse.json({
      ...phase26Distribution,
      overall: match,
      applied_filter: { cabin: match.cabin },
    })
  }),
  http.get('/api/v1/temporal-intelligence/booking-windows', ({ request }) => {
    const params = new URL(request.url).searchParams
    if (params.get('cabin') && params.get('airline')) {
      return HttpResponse.json({ detail: 'filters cannot be combined' }, { status: 422 })
    }
    return HttpResponse.json(phase26Windows)
  }),
  http.get('/api/v1/temporal-intelligence/routes', ({ request }) => {
    const search = new URL(request.url).searchParams.get('search')?.toLowerCase()
    const items = search
      ? phase26Routes.items.filter((row) => row.route_id.toLowerCase().includes(search))
      : phase26Routes.items
    return HttpResponse.json({ ...phase26Routes, total: items.length, items })
  }),
  http.get('/api/v1/temporal-intelligence/routes/:source/:destination', ({ params }) => {
    const id = `${params.source}-${params.destination}`.toLowerCase()
    const match = phase26Routes.items.find((row) => row.route_id.toLowerCase() === id)
    return match
      ? HttpResponse.json({ ...match, available: true, note: 'recorded' })
      : HttpResponse.json({ detail: 'Route not recorded' }, { status: 404 })
  }),
  http.get('/api/v1/temporal-intelligence/airlines', () =>
    HttpResponse.json(phase26Airlines),
  ),
  http.get('/api/v1/temporal-intelligence/cabins', () => HttpResponse.json(phase26Cabins)),
  http.get('/api/v1/temporal-intelligence/forecast-research', () =>
    HttpResponse.json(phase26Research),
  ),
  http.get('/api/v1/temporal-intelligence/data-limitations', () =>
    HttpResponse.json(phase26Limitations),
  ),
  http.get('/api/v1/temporal-intelligence/experiments', () =>
    HttpResponse.json(phase26Experiments),
  ),
  http.get('/api/v1/reliability/routes', ({ request }) => {
    const url = new URL(request.url)
    const search = (url.searchParams.get('search') ?? '').toLowerCase()
    const items = search
      ? phase25Routes.items.filter((row) => row.route_id.toLowerCase().includes(search))
      : phase25Routes.items
    return HttpResponse.json({ ...phase25Routes, items, total: items.length })
  }),
  http.get('/api/v1/reliability/routes/:source/:destination', () =>
    HttpResponse.json(phase25RouteDetail),
  ),
  http.get('/api/v1/reliability/calibration', () => HttpResponse.json(phase25Calibration)),
  http.get('/api/v1/reliability/ood-status', () => HttpResponse.json(phase25OodStatus)),
  http.get('/api/v1/reliability/airlines', () =>
    HttpResponse.json({ success: true, total: 1, items: [] }),
  ),
  http.get('/api/v1/reliability/cabins', () => HttpResponse.json({ success: true, items: [] })),
  http.get('/api/v1/model-research/overview', () => HttpResponse.json(phase24Overview)),
  http.get('/api/v1/model-research/comparison', () => HttpResponse.json(phase24Comparison)),
  http.get('/api/v1/model-research/segments', () => HttpResponse.json(phase24Segments)),
  http.get('/api/v1/model-research/leaderboard', () => HttpResponse.json(phase24Leaderboard)),
  http.get('/api/v1/model-research/experiments', () =>
    HttpResponse.json({ success: true, total: 0, limit: 50, offset: 0, items: [], note: '' }),
  ),

  http.get('/api/v1/data-intelligence/providers', () => HttpResponse.json(phase23Providers)),
  http.get('/api/v1/data-intelligence/quality', () => HttpResponse.json(phase23Quality)),
  http.get('/api/v1/data-intelligence/ingestions', () => HttpResponse.json(phase23Jobs)),
  http.post('/api/v1/data-intelligence/ingestions/preview', () =>
    HttpResponse.json(phase23Preview),
  ),
  http.post('/api/v1/data-intelligence/ingestions', () =>
    HttpResponse.json(phase23Import, { status: 201 }),
  ),
  http.get('/api/v1/data-intelligence/observations', () =>
    HttpResponse.json(phase23Observations),
  ),
  http.get('/api/v1/data-intelligence/fare-history', () => HttpResponse.json(phase23History)),
  http.get('/api/v1/predictions/:id', ({ params }) => {
    const item = historyResponse.items.find((record) => record.id === Number(params.id))
    if (!item) {
      return HttpResponse.json({ detail: `No prediction with id ${params.id}.` }, { status: 404 })
    }
    return HttpResponse.json(item)
  }),
]

export const server = setupServer(...handlers)
