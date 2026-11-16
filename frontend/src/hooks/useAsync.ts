import { useCallback, useEffect, useRef, useState } from 'react'

import { ApiError } from '../lib/api/client'

export interface AsyncState<T> {
  data: T | null
  error: ApiError | null
  loading: boolean
  reload: () => void
}

/**
 * Runs an abortable request and tracks loading/error/data.
 *
 * The loader receives an AbortSignal that fires on unmount, dependency change and reload, so a
 * superseded request can never overwrite fresher state.
 */
export function useAsync<T>(
  loader: (signal: AbortSignal) => Promise<T>,
  deps: readonly unknown[],
  options?: { enabled?: boolean },
): AsyncState<T> {
  const enabled = options?.enabled ?? true
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [loading, setLoading] = useState(enabled)
  const [nonce, setNonce] = useState(0)

  const loaderRef = useRef(loader)
  loaderRef.current = loader

  const reload = useCallback(() => setNonce((value) => value + 1), [])

  useEffect(() => {
    if (!enabled) {
      setLoading(false)
      return
    }
    const controller = new AbortController()
    let active = true
    setLoading(true)
    setError(null)

    loaderRef
      .current(controller.signal)
      .then((result) => {
        if (!active) return
        setData(result)
      })
      .catch((caught: unknown) => {
        if (!active || controller.signal.aborted) return
        setError(caught instanceof ApiError ? caught : new ApiError({
          message: caught instanceof Error ? caught.message : 'Request failed.',
          code: 'UNKNOWN_ERROR',
          status: 0,
        }))
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
      controller.abort()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, nonce, enabled])

  return { data, error, loading, reload }
}
