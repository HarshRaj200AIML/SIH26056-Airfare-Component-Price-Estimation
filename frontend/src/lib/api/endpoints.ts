import { ApiError, http, toApiError } from './client'
import type {
  TemporalAirlines,
  TemporalBookingWindows,
  TemporalCabins,
  TemporalExperiments,
  TemporalFareDistribution,
  TemporalForecastResearch,
  TemporalLimitations,
  TemporalOverview,
  TemporalRouteRow,
  TemporalRoutes,
  AdviceRequestInput,
  BatchErrors,
  BatchLimits,
  BatchPredictionSummary,
  BatchResults,
  BatchUnlimitedResult,
  BatchUploadResponse,
  AdviceResponse,
  AirlinesResponse,
  DataProvidersResponse,
  DataQualitySummary,
  FareHistory,
  FareObservations,
  IngestionImport,
  IngestionJob,
  IngestionJobs,
  IngestionPreview,
  IngestionReport,
  AlertCreateInput,
  AlertEvaluation,
  AlertRecord,
  AlertsList,
  AlternativesResponse,
  AnomalyDetectInput,
  AnomalyDetection,
  AnomalyHistory,
  AnomalySummary,
  EcoCompareResponse,
  EcoEstimateInput,
  EcoEstimateResponse,
  EcoMethodology,
  EvaluationAirlineResponse,
  EvaluationCabinResponse,
  EvaluationComparison,
  EvaluationExperiments,
  EvaluationLimitations,
  EvaluationModels,
  EvaluationOverview,
  EvaluationResidual,
  EvaluationRouteResponse,
  EvaluateAllResponse,
  NotificationsList,
  RouteOptimizeInput,
  RouteOptimizeResponse,
  CabinsResponse,
  ExplanationAnswerResponse,
  ExplanationRequestInput,
  ExplanationResponse,
  PredictionExplanationResponse,
  FareCalendarRequestInput,
  FareCalendarResponse,
  HealthResponse,
  ModelInfoResponse,
  PaginatedPredictions,
  PredictionRecord,
  PredictionRequestInput,
  PredictionResponse,
  ReadinessResponse,
  ResearchComparison,
  ResearchExperiments,
  ResearchLeaderboard,
  ResearchOverview,
  ResearchSegments,
  ReliabilityCalibration,
  ReliabilityOodStatus,
  ReliabilityOverview,
  ReliabilityRouteDetail,
  ReliabilityRoutes,
  RoutesResponse,
  StopsResponse,
} from './types'

/** Every request accepts an AbortSignal so a route change cancels in-flight work. */
export interface RequestOptions {
  signal?: AbortSignal
  params?: Record<string, string | number | undefined>
  /** Per-request override; batch upload and prediction need more than the 20 s default. */
  timeout?: number
}

async function get<T>(url: string, options?: RequestOptions): Promise<T> {
  try {
    const response = await http.get<T>(url, {
      signal: options?.signal,
      params: options?.params,
      timeout: options?.timeout,
    })
    return response.data
  } catch (error) {
    throw toApiError(error)
  }
}

async function post<T>(url: string, body: unknown, options?: RequestOptions): Promise<T> {
  try {
    const response = await http.post<T>(url, body, {
      signal: options?.signal,
      timeout: options?.timeout,
    })
    return response.data
  } catch (error) {
    throw toApiError(error)
  }
}

async function patch<T>(url: string, body: unknown, options?: RequestOptions): Promise<T> {
  try {
    const response = await http.patch<T>(url, body, { signal: options?.signal })
    return response.data
  } catch (error) {
    throw toApiError(error)
  }
}

async function remove(url: string, options?: RequestOptions): Promise<void> {
  try {
    await http.delete(url, { signal: options?.signal })
  } catch (error) {
    throw toApiError(error)
  }
}

const V1 = '/api/v1'
const BATCH = `${V1}/batch-predictions`
const DATA = `${V1}/data-intelligence`
/** A 500-row prediction plus exports can exceed the 20 s default; the server caps its own work. */
const BATCH_TIMEOUT = 180_000

async function getBlob(url: string, options?: RequestOptions): Promise<Blob> {
  try {
    const response = await http.get<Blob>(url, {
      signal: options?.signal,
      responseType: 'blob',
      timeout: options?.timeout,
    })
    return response.data
  } catch (error) {
    throw toApiError(error)
  }
}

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

/**
 * A calendar that is not a days_left scenario, or that has no rows, cannot be rendered honestly: the
 * axis and the "no date effects" flag are part of the contract, so a response missing either is
 * treated as broken rather than displayed with a default.
 */
function guardCalendar(data: unknown): void {
  const body = data as {
    axis?: unknown
    date_effects_available?: unknown
    windows?: unknown
    summary?: unknown
    model?: unknown
  }
  if (
    body?.axis !== 'days_left' ||
    body?.date_effects_available !== false ||
    !Array.isArray(body.windows) ||
    body.windows.length === 0 ||
    typeof body.summary !== 'object' ||
    body.summary === null ||
    !body.model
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

/**
 * The Phase 19 response is only usable when its additivity check and deterministic prose are
 * present. Rendering an explanation without them would hide a failed reconciliation.
 */
function guardPredictionExplanation(data: unknown): void {
  guardExplanation(data)
  const body = data as {
    reconciliation?: {
      within_tolerance?: unknown
      status?: unknown
      difference_inr?: unknown
    }
    human?: { summary?: unknown; bullets?: unknown }
    method?: unknown
    disclaimer?: unknown
  }
  if (
    !body.reconciliation ||
    typeof body.reconciliation.within_tolerance !== 'boolean' ||
    typeof body.reconciliation.difference_inr !== 'number' ||
    !body.human ||
    typeof body.human.summary !== 'string' ||
    !Array.isArray(body.human.bullets) ||
    typeof body.method !== 'string' ||
    typeof body.disclaimer !== 'string'
  ) {
    throw invalidResponse()
  }
}

function guardExplanationAnswer(data: unknown): void {
  const body = data as {
    answer?: unknown
    grounded?: unknown
    facts_used?: unknown
    limitations?: unknown
  }
  if (
    typeof body?.answer !== 'string' ||
    typeof body.grounded !== 'boolean' ||
    !Array.isArray(body.facts_used) ||
    !Array.isArray(body.limitations)
  ) {
    throw invalidResponse()
  }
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

  fareCalendar: async (payload: FareCalendarRequestInput, options?: RequestOptions) => {
    const data = await post<FareCalendarResponse>(`${V1}/fare-calendar`, payload, options)
    guardCalendar(data)
    return data
  },

  explain: async (payload: ExplanationRequestInput, options?: RequestOptions) => {
    const data = await post<ExplanationResponse>(`${V1}/predict/explain`, payload, options)
    guardExplanation(data)
    return data
  },

  /** Phase 19: reconciled SHAP explanation with deterministic prose. */
  explainPrediction: async (payload: ExplanationRequestInput, options?: RequestOptions) => {
    const data = await post<PredictionExplanationResponse>(
      `${V1}/explanations/predict`,
      payload,
      options,
    )
    guardPredictionExplanation(data)
    return data
  },

  /** Phase 19: deterministic answer grounded in a server-recomputed explanation. */
  askExplanation: async (
    payload: ExplanationRequestInput & { question: string },
    options?: RequestOptions,
  ) => {
    const data = await post<ExplanationAnswerResponse>(
      `${V1}/explanations/ask`,
      payload,
      options,
    )
    guardExplanationAnswer(data)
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

  /* ------------------------------------------------------- Phase 21 model evaluation */
  modelEvaluationOverview: (options?: RequestOptions) =>
    get<EvaluationOverview>(`${V1}/model-evaluation/overview`, options),

  modelEvaluationModels: (options?: RequestOptions) =>
    get<EvaluationModels>(`${V1}/model-evaluation/models`, options),

  modelEvaluationComparison: (options?: RequestOptions) =>
    get<EvaluationComparison>(`${V1}/model-evaluation/comparison`, options),

  modelEvaluationRoutes: (
    params: {
      candidate?: string
      search?: string
      sort?: string
      order?: 'asc' | 'desc'
      limit: number
      offset: number
    },
    options?: RequestOptions,
  ) =>
    get<EvaluationRouteResponse>(`${V1}/model-evaluation/routes`, {
      signal: options?.signal,
      params,
    }),

  modelEvaluationAirlines: (
    params: {
      candidate?: string
      search?: string
      sort?: string
      order?: 'asc' | 'desc'
      limit: number
      offset: number
    },
    options?: RequestOptions,
  ) =>
    get<EvaluationAirlineResponse>(`${V1}/model-evaluation/airlines`, {
      signal: options?.signal,
      params,
    }),

  modelEvaluationCabins: (params: { candidate?: string }, options?: RequestOptions) =>
    get<EvaluationCabinResponse>(`${V1}/model-evaluation/cabins`, {
      signal: options?.signal,
      params,
    }),

  modelEvaluationResiduals: (options?: RequestOptions) =>
    get<EvaluationResidual>(`${V1}/model-evaluation/residuals`, options),

  modelEvaluationExperiments: (options?: RequestOptions) =>
    get<EvaluationExperiments>(`${V1}/model-evaluation/experiments`, options),

  modelEvaluationLimitations: (options?: RequestOptions) =>
    get<EvaluationLimitations>(`${V1}/model-evaluation/limitations`, options),

  /* ------------------------------------------------------- Phase 24 model research (read-only) */

  modelResearchOverview: (options?: RequestOptions) =>
    get<ResearchOverview>(`${V1}/model-research/overview`, options),

  modelResearchExperiments: (
    params: { stage?: string; family?: string; status?: string; limit: number; offset: number },
    options?: RequestOptions,
  ) =>
    get<ResearchExperiments>(`${V1}/model-research/experiments`, {
      signal: options?.signal,
      params,
    }),

  modelResearchComparison: (
    params: { stage?: string; family?: string },
    options?: RequestOptions,
  ) =>
    get<ResearchComparison>(`${V1}/model-research/comparison`, {
      signal: options?.signal,
      params,
    }),

  modelResearchSegments: (
    params: { dimension: string; limit: number; offset: number },
    options?: RequestOptions,
  ) =>
    get<ResearchSegments>(`${V1}/model-research/segments`, {
      signal: options?.signal,
      params,
    }),

  modelResearchLeaderboard: (options?: RequestOptions) =>
    get<ResearchLeaderboard>(`${V1}/model-research/leaderboard`, options),

  /* ------------------------------------------------------- Phase 25 route reliability (read-only) */

  reliabilityOverview: (options?: RequestOptions) =>
    get<ReliabilityOverview>(`${V1}/reliability/overview`, options),

  reliabilityRoutes: (
    params: { search?: string; sort?: string; order?: 'asc' | 'desc'; limit: number; offset: number },
    options?: RequestOptions,
  ) => get<ReliabilityRoutes>(`${V1}/reliability/routes`, { signal: options?.signal, params }),

  reliabilityRouteDetail: (source: string, destination: string, options?: RequestOptions) =>
    get<ReliabilityRouteDetail>(
      `${V1}/reliability/routes/${encodeURIComponent(source)}/${encodeURIComponent(destination)}`,
      options,
    ),

  reliabilityAirlines: (options?: RequestOptions) =>
    get<{ success: boolean; total: number; items: unknown[] }>(`${V1}/reliability/airlines`, options),

  reliabilityCabins: (options?: RequestOptions) =>
    get<{ success: boolean; items: unknown[] }>(`${V1}/reliability/cabins`, options),

  reliabilityCalibration: (options?: RequestOptions) =>
    get<ReliabilityCalibration>(`${V1}/reliability/calibration`, options),

  reliabilityOodStatus: (options?: RequestOptions) =>
    get<ReliabilityOodStatus>(`${V1}/reliability/ood-status`, options),

  history: (params: { limit: number; offset: number }, options?: RequestOptions) =>
    get<PaginatedPredictions>(`${V1}/predictions`, { signal: options?.signal, params }),

  historyItem: (id: number, options?: RequestOptions) =>
    get<PredictionRecord>(`${V1}/predictions/${id}`, options),

  /* ------------------------------------------------------- Phase 12–15 */

  optimizeRoute: (payload: RouteOptimizeInput, options?: RequestOptions) =>
    post<RouteOptimizeResponse>(`${V1}/routes/optimize`, payload, options),

  routeAlternatives: (
    params: { source_city: string; destination_city: string; cabin?: string; days_left?: number },
    options?: RequestOptions,
  ) => get<AlternativesResponse>(`${V1}/routes/alternatives`, { signal: options?.signal, params }),

  detectAnomaly: (payload: AnomalyDetectInput, options?: RequestOptions) =>
    post<AnomalyDetection>(`${V1}/anomalies/detect`, payload, options),

  anomalyHistory: (
    params: { limit?: number; offset?: number; cabin?: string; classification?: string } = {},
    options?: RequestOptions,
  ) => get<AnomalyHistory>(`${V1}/anomalies/history`, { signal: options?.signal, params }),

  anomalySummary: (options?: RequestOptions) =>
    get<AnomalySummary>(`${V1}/anomalies/summary`, options),

  createAlert: (payload: AlertCreateInput, options?: RequestOptions) =>
    post<AlertRecord>(`${V1}/alerts`, payload, options),

  alerts: (options?: RequestOptions) =>
    get<AlertsList>(`${V1}/alerts`, { signal: options?.signal }),

  updateAlert: (
    alertId: string,
    payload: Partial<Pick<AlertRecord, 'status' | 'threshold_fare' | 'cooldown_minutes' | 'name'>>,
    options?: RequestOptions,
  ) => patch<AlertRecord>(`${V1}/alerts/${alertId}`, payload, options),

  deleteAlert: (alertId: string, options?: RequestOptions) =>
    remove(`${V1}/alerts/${alertId}`, options),

  evaluateAlert: (alertId: string, options?: RequestOptions) =>
    post<AlertEvaluation>(`${V1}/alerts/${alertId}/evaluate`, {}, options),

  evaluateAllAlerts: (options?: RequestOptions) =>
    post<EvaluateAllResponse>(`${V1}/alerts/evaluate`, {}, options),

  notifications: (options?: RequestOptions) =>
    get<NotificationsList>(`${V1}/notifications`, { signal: options?.signal }),

  ecoEstimate: (payload: EcoEstimateInput, options?: RequestOptions) =>
    post<EcoEstimateResponse>(`${V1}/eco/estimate`, payload, options),

  ecoCompare: (
    payload: {
      routes: { source_city: string; destination_city: string; stops?: number }[]
      cabin?: string
      passengers?: number
    },
    options?: RequestOptions,
  ) => post<EcoCompareResponse>(`${V1}/eco/compare`, payload, options),

  ecoMethodology: (options?: RequestOptions) =>
    get<EcoMethodology>(`${V1}/eco/methodology`, options),

  /* ------------------------------------------------------- Phase 18 batch upload */

  batchLimits: (options?: RequestOptions) =>
    get<BatchLimits>(`${BATCH}/limits`, options),

  batchTemplate: (options?: RequestOptions) =>
    getBlob(`${BATCH}/template`, { signal: options?.signal, timeout: BATCH_TIMEOUT }),

  batchUpload: async (file: File, options?: RequestOptions): Promise<BatchUploadResponse> => {
    const form = new FormData()
    form.append('file', file)
    try {
      const response = await http.post<BatchUploadResponse>(`${BATCH}/upload`, form, {
        signal: options?.signal,
        timeout: BATCH_TIMEOUT,
      })
      return response.data
    } catch (error) {
      throw toApiError(error)
    }
  },

  batchValidate: (
    jobId: string,
    mapping: Record<string, string>,
    options?: RequestOptions,
  ) =>
    post<BatchUploadResponse>(`${BATCH}/${jobId}/validate`, { mapping }, {
      signal: options?.signal,
      timeout: BATCH_TIMEOUT,
    }),

  batchPredict: (
    jobId: string,
    payload: { mapping?: Record<string, string>; include_actual_fare_evaluation?: boolean } = {},
    options?: RequestOptions,
  ) =>
    post<BatchPredictionSummary>(`${BATCH}/${jobId}/predict`, payload, {
      signal: options?.signal,
      timeout: BATCH_TIMEOUT,
    }),

  batchResults: (
    jobId: string,
    params: {
      limit: number
      offset: number
      query?: string
      sort?: string
      order?: 'asc' | 'desc'
    },
    options?: RequestOptions,
  ) =>
    get<BatchResults>(`${BATCH}/${jobId}/results`, {
      signal: options?.signal,
      params,
    }),

  batchErrors: (jobId: string, options?: RequestOptions) =>
    get<BatchErrors>(`${BATCH}/${jobId}/errors`, { signal: options?.signal }),

  batchDelete: (jobId: string, options?: RequestOptions) =>
    remove(`${BATCH}/${jobId}`, options),

  batchDownload: (
    jobId: string,
    format: 'csv' | 'xlsx' | 'errors',
    options?: RequestOptions,
  ) => getBlob(`${BATCH}/${jobId}/download/${format}`, { signal: options?.signal, timeout: BATCH_TIMEOUT }),

  /** No row or size limit: the server streams the file to disk and scores every row. */
  batchUploadUnlimited: async (
    file: File,
    options?: RequestOptions,
  ): Promise<BatchUnlimitedResult> => {
    const form = new FormData()
    form.append('file', file)
    try {
      const response = await http.post<BatchUnlimitedResult>(`${BATCH}/upload-unlimited`, form, {
        signal: options?.signal,
        // 0 disables the client timeout: a whole large file can legitimately take minutes.
        timeout: 0,
      })
      return response.data
    } catch (error) {
      throw toApiError(error)
    }
  },

  batchUnlimitedDownload: (jobId: string, options?: RequestOptions) =>
    getBlob(`${BATCH}/${jobId}/download/unlimited`, {
      signal: options?.signal,
      timeout: 0,
    }),

  /* ------------------------------------------------------- Phase 23 data intelligence */

  dataProviders: (options?: RequestOptions) =>
    get<DataProvidersResponse>(`${DATA}/providers`, options),

  dataQuality: (options?: RequestOptions) =>
    get<DataQualitySummary>(`${DATA}/quality`, options),

  dataIngestions: (
    params: { limit: number; offset: number },
    options?: RequestOptions,
  ) => get<IngestionJobs>(`${DATA}/ingestions`, { signal: options?.signal, params }),

  dataJob: (jobId: string, options?: RequestOptions) =>
    get<IngestionJob>(`${DATA}/ingestions/${jobId}`, options),

  dataReport: (
    jobId: string,
    params: { limit: number; offset: number },
    options?: RequestOptions,
  ) =>
    get<IngestionReport>(`${DATA}/ingestions/${jobId}/report`, {
      signal: options?.signal,
      params,
    }),

  dataPreview: async (file: File, provider: string | null, options?: RequestOptions) => {
    const form = new FormData()
    form.append('file', file)
    if (provider) form.append('provider', provider)
    try {
      const response = await http.post<IngestionPreview>(`${DATA}/ingestions/preview`, form, {
        signal: options?.signal,
        timeout: BATCH_TIMEOUT,
      })
      return response.data
    } catch (error) {
      throw toApiError(error)
    }
  },

  dataImport: async (file: File, provider: string | null, options?: RequestOptions) => {
    const form = new FormData()
    form.append('file', file)
    if (provider) form.append('provider', provider)
    try {
      const response = await http.post<IngestionImport>(`${DATA}/ingestions`, form, {
        signal: options?.signal,
        timeout: BATCH_TIMEOUT,
      })
      return response.data
    } catch (error) {
      throw toApiError(error)
    }
  },

  dataObservations: (
    params: {
      limit: number
      offset: number
      origin?: string
      destination?: string
      cabin_class?: string
      provider?: string
    },
    options?: RequestOptions,
  ) =>
    get<FareObservations>(`${DATA}/observations`, { signal: options?.signal, params }),

  dataFareHistory: (
    params: { origin: string; destination: string; cabin_class?: string },
    options?: RequestOptions,
  ) => get<FareHistory>(`${DATA}/fare-history`, { signal: options?.signal, params }),

  /* ------------------------------------------------ Phase 26 temporal intelligence (read-only) */
  temporalOverview: (options?: RequestOptions) =>
    get<TemporalOverview>(`${V1}/temporal-intelligence/overview`, options),
  temporalFareDistribution: (cabin?: string, options?: RequestOptions) =>
    get<TemporalFareDistribution>(`${V1}/temporal-intelligence/fare-distribution`, {
      signal: options?.signal,
      params: { cabin },
    }),
  temporalBookingWindows: (
    params: { cabin?: string; airline?: string },
    options?: RequestOptions,
  ) =>
    get<TemporalBookingWindows>(`${V1}/temporal-intelligence/booking-windows`, {
      signal: options?.signal,
      params,
    }),
  temporalRoutes: (
    params: { search?: string; sort?: string; order?: string; limit?: number; offset?: number },
    options?: RequestOptions,
  ) =>
    get<TemporalRoutes>(`${V1}/temporal-intelligence/routes`, {
      signal: options?.signal,
      params,
    }),
  temporalRouteDetail: (source: string, destination: string, options?: RequestOptions) =>
    get<TemporalRouteRow & { available: boolean; note: string }>(
      `${V1}/temporal-intelligence/routes/${encodeURIComponent(source)}/${encodeURIComponent(destination)}`,
      options,
    ),
  temporalAirlines: (
    params: { cabin?: string; sort?: string; order?: string },
    options?: RequestOptions,
  ) =>
    get<TemporalAirlines>(`${V1}/temporal-intelligence/airlines`, {
      signal: options?.signal,
      params,
    }),
  temporalCabins: (options?: RequestOptions) =>
    get<TemporalCabins>(`${V1}/temporal-intelligence/cabins`, options),
  temporalForecastResearch: (options?: RequestOptions) =>
    get<TemporalForecastResearch>(`${V1}/temporal-intelligence/forecast-research`, options),
  temporalDataLimitations: (options?: RequestOptions) =>
    get<TemporalLimitations>(`${V1}/temporal-intelligence/data-limitations`, options),
  temporalExperiments: (
    params: { limit?: number; offset?: number },
    options?: RequestOptions,
  ) =>
    get<TemporalExperiments>(`${V1}/temporal-intelligence/experiments`, {
      signal: options?.signal,
      params,
    }),
}
