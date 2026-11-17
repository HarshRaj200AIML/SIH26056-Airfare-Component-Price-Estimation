import { ApiError, http, toApiError } from './client'
import type {
  AdviceRequestInput,
  AdviceResponse,
  AirlinesResponse,
  CabinsResponse,
  ExplanationRequestInput,
  ExplanationResponse,
  HealthResponse,
  ModelInfoResponse,
  PaginatedPredictions,
  PredictionRecord,
  PredictionRequestInput,
  PredictionResponse,
  ReadinessResponse,
  RoutesResponse,
  StopsResponse,
} from './types'

/** Every request accepts an AbortSignal so a route change cancels in-flight work. */
export interface RequestOptions {
  signal?: AbortSignal
  params?: Record<string, string | number | undefined>
}

async function get<T>(url: string, options?: RequestOptions): Promise<T> {
  try {
    const response = await http.get<T>(url, {
      signal: options?.signal,
      params: options?.params,
    })
    return response.data
  } catch (error) {
    throw toApiError(error)
  }
}

async function post<T>(url: string, body: unknown, options?: RequestOptions): Promise<T> {
  try {
    const response = await http.post<T>(url, body, { signal: options?.signal })
    return response.data
  } catch (error) {
    throw toApiError(error)
  }
}

const V1 = '/api/v1'

function invalidResponse(): ApiError {
  return new ApiError({
    message: 'The prediction service returned an unexpected response. Please try again.',
    code: 'INVALID_RESPONSE',
    status: 0,
  })
}

/**
 * The advisor's whole point is the decision, so an unknown decision string is a broken response, not
 * a label to render hopefully.
 */
function guardAdvice(data: unknown): void {
  const body = data as { decision?: unknown; reason_code?: unknown }
  const decisions = ['book', 'wait', 'insufficient_evidence']
  if (
    typeof body?.decision !== 'string' ||
    !decisions.includes(body.decision) ||
    typeof body.reason_code !== 'string'
  ) {
    throw invalidResponse()
  }
  guardPrediction(data)
}

/**
 * Minimal runtime guard for the two POST endpoints. TypeScript types are erased at runtime, so a
 * proxy, a stale backend or a partial deployment could hand back a shape the UI cannot render —
 * which previously blanked the whole page. Failing here produces a normal, explainable error instead.
 */
function guardPrediction(data: unknown): void {
  const body = data as { prediction?: unknown; model?: unknown }
  const prediction = body?.prediction as { estimated_fare?: unknown; lower_bound?: unknown; upper_bound?: unknown } | undefined
  if (
    !prediction ||
    typeof prediction.estimated_fare !== 'number' ||
    !Number.isFinite(prediction.estimated_fare) ||
    !body?.model
  ) {
    throw invalidResponse()
  }
}

function guardExplanation(data: unknown): void {
  const body = data as {
    contributions?: unknown
    baseline_fare?: unknown
    positive_total_inr?: unknown
    negative_total_inr?: unknown
    prediction?: unknown
  }
  if (
    !Array.isArray(body?.contributions) ||
    typeof body.baseline_fare !== 'number' ||
    typeof body.positive_total_inr !== 'number' ||
    typeof body.negative_total_inr !== 'number'
  ) {
    throw invalidResponse()
  }
  guardPrediction(data)
}

/** Thin, typed wrappers over the Phase 4 endpoints. No response is ever synthesised here. */
export const api = {
  health: (options?: RequestOptions) => get<HealthResponse>('/health', options),
  /**
   * `/ready` answers 503 when a dependency is down, but that body is still the useful payload
   * (readiness flag, per-check detail, message). Treat 200 and 503 as data instead of an error so
   * the status page can show *why* the service is not ready.
   */
  readiness: async (options?: RequestOptions): Promise<ReadinessResponse> => {
    try {
      const response = await http.get<ReadinessResponse>('/ready', {
        signal: options?.signal,
        validateStatus: (status) => status === 200 || status === 503,
      })
      return response.data
    } catch (error) {
      throw toApiError(error)
    }
  },

  predict: async (payload: PredictionRequestInput, options?: RequestOptions) => {
    const data = await post<PredictionResponse>(`${V1}/predict`, payload, options)
    guardPrediction(data)
    return data
  },

  advise: async (payload: AdviceRequestInput, options?: RequestOptions) => {
    const data = await post<AdviceResponse>(`${V1}/advice`, payload, options)
    guardAdvice(data)
    return data
  },

  explain: async (payload: ExplanationRequestInput, options?: RequestOptions) => {
    const data = await post<ExplanationResponse>(`${V1}/predict/explain`, payload, options)
    guardExplanation(data)
    return data
  },

  airlines: (options?: RequestOptions) => get<AirlinesResponse>(`${V1}/airlines`, options),

  routes: (
    params?: { source_city?: string; destination_city?: string },
    options?: RequestOptions,
  ) => get<RoutesResponse>(`${V1}/routes`, { signal: options?.signal, params }),

  cabins: (options?: RequestOptions) => get<CabinsResponse>(`${V1}/cabins`, options),
  stops: (options?: RequestOptions) => get<StopsResponse>(`${V1}/stops`, options),

  modelInfo: (options?: RequestOptions) => get<ModelInfoResponse>(`${V1}/model-info`, options),

  history: (params: { limit: number; offset: number }, options?: RequestOptions) =>
    get<PaginatedPredictions>(`${V1}/predictions`, { signal: options?.signal, params }),

  historyItem: (id: number, options?: RequestOptions) =>
    get<PredictionRecord>(`${V1}/predictions/${id}`, options),
}
