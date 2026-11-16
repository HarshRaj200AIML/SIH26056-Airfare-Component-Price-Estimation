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
  http.post('/api/v1/predict', () => HttpResponse.json(predictionResponse)),
  http.post('/api/v1/predict/explain', () => HttpResponse.json(explanationResponse)),
  http.get('/api/v1/predictions', () => HttpResponse.json(historyResponse)),
  http.get('/api/v1/predictions/:id', ({ params }) => {
    const item = historyResponse.items.find((record) => record.id === Number(params.id))
    if (!item) {
      return HttpResponse.json({ detail: `No prediction with id ${params.id}.` }, { status: 404 })
    }
    return HttpResponse.json(item)
  }),
]

export const server = setupServer(...handlers)
