import axios, { type AxiosError, type InternalAxiosRequestConfig } from 'axios'

import type { ApiErrorBody } from './types'

/**
 * A single error shape for the whole UI, so every screen can render the backend's message.
 * `code` mirrors the backend error codes (UNKNOWN_CATEGORY, OUT_OF_SUPPORT, RATE_LIMITED, …) and adds
 * client-side codes for transport failures.
 */
export class ApiError extends Error {
  readonly code: string
  readonly status: number
  readonly details?: Record<string, unknown>
  readonly requestId?: string
  readonly retryAfterSeconds?: number

  constructor(options: {
    message: string
    code: string
    status: number
    details?: Record<string, unknown>
    requestId?: string
    retryAfterSeconds?: number
  }) {
    super(options.message)
    this.name = 'ApiError'
    this.code = options.code
    this.status = options.status
    this.details = options.details
    this.requestId = options.requestId
    this.retryAfterSeconds = options.retryAfterSeconds
  }
}

/**
 * Base URL comes from the environment only. Empty string means "same origin", which is what the dev
 * server proxy expects. No credential is ever compiled into this file.
 */
export const API_BASE_URL: string = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

const API_KEY_STORAGE = 'sih26056.apiKey'

export function getStoredApiKey(): string {
  if (typeof window === 'undefined') return ''
  try {
    return window.localStorage.getItem(API_KEY_STORAGE) ?? ''
  } catch {
    return ''
  }
}

export function setStoredApiKey(key: string): void {
  if (typeof window === 'undefined') return
  try {
    if (key) window.localStorage.setItem(API_KEY_STORAGE, key)
    else window.localStorage.removeItem(API_KEY_STORAGE)
  } catch {
    /* storage unavailable (private mode) — the key simply is not remembered */
  }
}

export const http = axios.create({
  baseURL: API_BASE_URL,
  timeout: 20_000,
  headers: { Accept: 'application/json' },
})

// Attach the optional shared history key. It is read from storage at request time, never hardcoded.
http.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const url = config.url ?? ''
  const needsApiKey =
    url.startsWith('/api/v1/predictions') ||
    url.startsWith('/api/v1/batch-predictions') ||
    url.startsWith('/api/v1/data-intelligence')
  if (needsApiKey) {
    const key = getStoredApiKey()
    if (key) config.headers.set('X-API-Key', key)
  }
  return config
})

function headerValue(headers: unknown, name: string): string | undefined {
  if (!headers || typeof headers !== 'object') return undefined
  const record = headers as Record<string, unknown>
  const value = record[name] ?? record[name.toLowerCase()]
  return typeof value === 'string' ? value : undefined
}

function isApiErrorBody(data: unknown): data is ApiErrorBody {
  return (
    typeof data === 'object' &&
    data !== null &&
    'error' in data &&
    typeof (data as { error?: unknown }).error === 'object'
  )
}

/**
 * `/api/v1/predictions/{id}` is the only per-record endpoint in the API, so it is the only path where
 * a 404 legitimately means "that record does not exist". Everywhere else a 404 means the address the
 * UI is calling does not expose the endpoint — for example another service holding the API port.
 * Conflating the two turned a totally unreachable backend into "That record does not exist." on every
 * page, which sent users looking for a missing row instead of a misconfigured port.
 */
const RECORD_PATH = /\/api\/v1\/predictions\/\d+\/?$/

function endpointNotFoundMessage(method: string, path: string): string {
  const target = path ? `${method} ${path}` : 'this endpoint'
  return (
    `The API at this address does not expose ${target}. Check the API port: a different service ` +
    'answering on it returns 404 for every path.'
  )
}

/** Turn any thrown value into an ApiError, or return the original cancellation. */
export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error

  if (axios.isCancel(error)) {
    return new ApiError({ message: 'Request cancelled.', code: 'CANCELLED', status: 0 })
  }

  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<unknown>
    const response = axiosError.response
    const body = response?.data
    const retryAfter = headerValue(response?.headers, 'retry-after')
    const retryAfterSeconds = retryAfter ? Number.parseInt(retryAfter, 10) : undefined

    if (!response) {
      const timedOut = axiosError.code === 'ECONNABORTED'
      return new ApiError({
        message: timedOut
          ? 'The prediction service took too long to respond. Please try again.'
          : 'Cannot reach the prediction service. Check that the API is running and CORS allows this origin.',
        code: timedOut ? 'TIMEOUT' : 'NETWORK_ERROR',
        status: 0,
      })
    }

    const requestPath = typeof axiosError.config?.url === 'string' ? axiosError.config.url : ''
    const method = (axiosError.config?.method ?? 'get').toUpperCase()
    const isRecordRequest = RECORD_PATH.test(requestPath)

    if (isApiErrorBody(body)) {
      // A 404 outside the one per-record path is a routing/configuration problem, not a missing row,
      // even when the server wraps it in the standard envelope (FastAPI answers "Not Found").
      if (response.status === 404 && !isRecordRequest) {
        return new ApiError({
          message: endpointNotFoundMessage(method, requestPath),
          code: 'ENDPOINT_NOT_FOUND',
          status: response.status,
          details: body.error.details,
          requestId: body.request_id,
          retryAfterSeconds,
        })
      }
      return new ApiError({
        message: body.error.message,
        code: body.error.code,
        status: response.status,
        details: body.error.details,
        requestId: body.request_id,
        retryAfterSeconds,
      })
    }

    // FastAPI's own HTTPException shape, used by 404s raised inside routes.
    const detail =
      typeof body === 'object' && body !== null && 'detail' in body
        ? (body as { detail?: unknown }).detail
        : undefined

    // A 404 body that is not the backend envelope comes from something that is not this API (a
    // static server, a reverse proxy, or another application on the same port).
    if (response.status === 404) {
      return new ApiError({
        message: isRecordRequest
          ? 'That record does not exist.'
          : endpointNotFoundMessage(method, requestPath),
        code: isRecordRequest ? 'NOT_FOUND' : 'ENDPOINT_NOT_FOUND',
        status: 404,
        requestId: headerValue(response.headers, 'x-request-id'),
        retryAfterSeconds,
      })
    }

    const fallback: Record<number, { code: string; message: string }> = {
      401: {
        code: 'UNAUTHORIZED',
        message: 'This endpoint requires an API key. Add it under History → Access.',
      },
      413: { code: 'PAYLOAD_TOO_LARGE', message: 'The request payload is too large.' },
      429: {
        code: 'RATE_LIMITED',
        message: 'Too many requests. Wait a moment before trying again.',
      },
      503: {
        code: 'SERVICE_UNAVAILABLE',
        message: 'The service is temporarily unavailable. Check the status page for details.',
      },
    }

    const mapped = fallback[response.status]
    const message =
      mapped?.message ??
      (typeof detail === 'string'
        ? detail
        : `The service returned HTTP ${response.status}.`)

    return new ApiError({
      message,
      code: mapped?.code ?? 'HTTP_ERROR',
      status: response.status,
      details:
        typeof detail === 'string'
          ? undefined
          : ((detail as Record<string, unknown> | undefined) ?? undefined),
      requestId: headerValue(response.headers, 'x-request-id'),
      retryAfterSeconds,
    })
  }

  return new ApiError({
    message: error instanceof Error ? error.message : 'Something went wrong.',
    code: 'UNKNOWN_ERROR',
    status: 0,
  })
}
