import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type ReactNode,
} from 'react'

import type {
  ExplanationResponse,
  PredictionRequestInput,
  PredictionResponse,
} from '../lib/api/types'

interface StoredState {
  request: PredictionRequestInput | null
  result: PredictionResponse | null
  explanation: ExplanationResponse | null
}

interface PredictionContextValue extends StoredState {
  setPrediction: (request: PredictionRequestInput, result: PredictionResponse) => void
  setRequest: (request: PredictionRequestInput) => void
  setExplanation: (explanation: ExplanationResponse) => void
  clear: () => void
  hasResult: boolean
}

const STORAGE_KEY = 'sih26056.lastPrediction'

const EMPTY: StoredState = { request: null, result: null, explanation: null }

/**
 * Holds the most recent request/response so Results and Explain can render after a navigation or a
 * reload. Persisted to sessionStorage only — the authoritative record lives in the backend history.
 */
function readStored(): StoredState {
  if (typeof window === 'undefined') return EMPTY
  try {
    const raw = window.sessionStorage.getItem(STORAGE_KEY)
    if (!raw) return EMPTY
    const parsed = JSON.parse(raw) as Partial<StoredState>
    return {
      request: parsed.request ?? null,
      result: parsed.result ?? null,
      explanation: parsed.explanation ?? null,
    }
  } catch {
    return EMPTY
  }
}

function writeStored(state: StoredState): void {
  if (typeof window === 'undefined') return
  try {
    if (!state.request) window.sessionStorage.removeItem(STORAGE_KEY)
    else window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(state))
  } catch {
    /* sessionStorage unavailable — state still works in memory */
  }
}

const PredictionContext = createContext<PredictionContextValue | null>(null)

export function PredictionProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<StoredState>(readStored)

  const commit = useCallback((next: StoredState) => {
    setState(next)
    writeStored(next)
  }, [])

  const setPrediction = useCallback(
    (request: PredictionRequestInput, result: PredictionResponse) => {
      commit({ request, result, explanation: null })
    },
    [commit],
  )

  const setRequest = useCallback(
    (request: PredictionRequestInput) => {
      setState((current) => {
        const next = { ...current, request, explanation: null }
        writeStored(next)
        return next
      })
    },
    [],
  )

  const setExplanation = useCallback((explanation: ExplanationResponse) => {
    setState((current) => {
      const next = { ...current, explanation }
      writeStored(next)
      return next
    })
  }, [])

  const clear = useCallback(() => commit(EMPTY), [commit])

  const value = useMemo<PredictionContextValue>(
    () => ({
      ...state,
      setPrediction,
      setRequest,
      setExplanation,
      clear,
      hasResult: state.result !== null,
    }),
    [state, setPrediction, setRequest, setExplanation, clear],
  )

  return <PredictionContext.Provider value={value}>{children}</PredictionContext.Provider>
}

export function usePredictionStore(): PredictionContextValue {
  const context = useContext(PredictionContext)
  if (!context) throw new Error('usePredictionStore must be used inside PredictionProvider')
  return context
}
