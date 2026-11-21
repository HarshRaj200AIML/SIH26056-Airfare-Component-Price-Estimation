import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { server } from '../../tests/server'
import { errorEnvelope, historyResponse } from '../../tests/fixtures'
import { ApiError, API_BASE_URL, getStoredApiKey, setStoredApiKey, toApiError } from './client'
import { api } from './endpoints'

describe('API client', () => {
  it('uses same-origin requests by default and never embeds a credential', () => {
    expect(API_BASE_URL).toBe('')
    expect(JSON.stringify(import.meta.env).toLowerCase()).not.toContain('apikey=')
  })

  it('returns the typed payload from /predict', async () => {
    const result = await api.predict({
      airline: 'IndiGo',
      source_city: 'Delhi',
      destination_city: 'Mumbai',
      duration: 2.17,
      stops: 'zero',
      days_left: 15,
      cabin: 'Economy',
    })
    expect(result.prediction.estimated_fare).toBe(3390.58)
    expect(result.model.version).toBe('phase3-v1.0.0')
  })

  it('maps the backend error envelope to an ApiError with code, details and request id', async () => {
    server.use(
      http.post('/api/v1/predict', () => HttpResponse.json(errorEnvelope, { status: 422 })),
    )

    await expect(
      api.predict({
        airline: 'Emirates',
        source_city: 'Delhi',
        destination_city: 'Mumbai',
        duration: 2.17,
        stops: 'zero',
        days_left: 15,
        cabin: 'Economy',
      }),
    ).rejects.toMatchObject({
      name: 'ApiError',
      code: 'UNKNOWN_CATEGORY',
      status: 422,
      requestId: '7654d90696ec4dd8b68fdb57cbc1b595',
    })
  })

  it('explains 401 without leaking internals', async () => {
    server.use(
      http.get('/api/v1/predictions', () =>
        HttpResponse.json({ detail: 'Invalid or missing API key.' }, { status: 401 }),
      ),
    )
    await expect(api.history({ limit: 10, offset: 0 })).rejects.toMatchObject({
      code: 'UNAUTHORIZED',
      status: 401,
    })
  })

  it('surfaces 503 from the history endpoint', async () => {
    server.use(
      http.get('/api/v1/predictions', () =>
        HttpResponse.json(
          {
            success: false,
            error: { code: 'DATABASE_UNAVAILABLE', message: 'Prediction history is disabled.' },
            request_id: 'abc',
          },
          { status: 503 },
        ),
      ),
    )
    await expect(api.history({ limit: 10, offset: 0 })).rejects.toMatchObject({
      code: 'DATABASE_UNAVAILABLE',
      status: 503,
    })
  })

  it('sends the stored API key only on history requests', async () => {
    const seen: Array<string | null> = []
    server.use(
      http.get('/api/v1/predictions', ({ request }) => {
        seen.push(request.headers.get('x-api-key'))
        return HttpResponse.json(historyResponse)
      }),
    )

    setStoredApiKey('test-key-not-a-secret')
    expect(getStoredApiKey()).toBe('test-key-not-a-secret')
    await api.history({ limit: 10, offset: 0 })
    expect(seen).toEqual(['test-key-not-a-secret'])

    setStoredApiKey('')
    await api.history({ limit: 10, offset: 0 })
    expect(seen[1]).toBeNull()
  })

  it('cancels an in-flight request through its AbortSignal', async () => {
    server.use(
      http.post(
        '/api/v1/predict',
        async () => {
          await new Promise((resolve) => setTimeout(resolve, 150))
          return HttpResponse.json({})
        },
        { once: true },
      ),
    )
    const controller = new AbortController()
    const promise = api.predict(
      {
        airline: 'IndiGo',
        source_city: 'Delhi',
        destination_city: 'Mumbai',
        duration: 2,
        stops: 'zero',
        days_left: 10,
        cabin: 'Economy',
      },
      { signal: controller.signal },
    )
    controller.abort()
    await expect(promise).rejects.toMatchObject({ code: 'CANCELLED' })
  })

  it('reports a network failure as a reachable error, not a crash', () => {
    const mapped = toApiError(new Error('boom'))
    expect(mapped).toBeInstanceOf(ApiError)
    expect(mapped.code).toBe('UNKNOWN_ERROR')
  })

  describe('404 responses', () => {
    it('does not call an unreachable endpoint a missing record', async () => {
      server.use(
        http.get('/api/v1/model-info', () =>
          HttpResponse.json({ detail: 'Not Found' }, { status: 404 }),
        ),
      )

      await expect(api.modelInfo()).rejects.toMatchObject({
        code: 'ENDPOINT_NOT_FOUND',
        status: 404,
      })
      await expect(api.modelInfo()).rejects.toThrow(
        /does not expose GET \/api\/v1\/model-info/i,
      )
      await expect(api.modelInfo()).rejects.not.toThrow(/that record does not exist/i)
    })

    it('treats the backend envelope for an unknown route as a configuration problem', async () => {
      server.use(
        http.get('/health', () =>
          HttpResponse.json(
            { success: false, error: { code: 'NOT_FOUND', message: 'Not Found', details: {} } },
            { status: 404 },
          ),
        ),
      )

      await expect(api.health()).rejects.toMatchObject({
        code: 'ENDPOINT_NOT_FOUND',
        status: 404,
      })
      await expect(api.health()).rejects.toThrow(/does not expose GET \/health/i)
    })

    it('keeps a record 404 scoped to the record path', async () => {
      server.use(
        http.get('/api/v1/predictions/999', () =>
          HttpResponse.json({ detail: 'Not Found' }, { status: 404 }),
        ),
      )

      await expect(api.historyItem(999)).rejects.toMatchObject({
        code: 'NOT_FOUND',
        status: 404,
        message: 'That record does not exist.',
      })
    })

    it('preserves the backend message for a record 404 envelope', async () => {
      server.use(
        http.get('/api/v1/predictions/999', () =>
          HttpResponse.json(
            {
              success: false,
              error: { code: 'NOT_FOUND', message: 'No prediction with id 999.', details: {} },
              request_id: 'req-404',
            },
            { status: 404 },
          ),
        ),
      )

      await expect(api.historyItem(999)).rejects.toMatchObject({
        code: 'NOT_FOUND',
        status: 404,
        message: 'No prediction with id 999.',
        requestId: 'req-404',
      })
    })
  })
})
