import { useCallback, useEffect, useState } from 'react'
import { ApiError } from '../api/client'

export type ResourceState<T> =
  | { status: 'loading'; data: undefined; error: undefined }
  | { status: 'success'; data: T; error: undefined }
  | { status: 'error'; data: undefined; error: ApiError }

/**
 * Loads data from the API with loading / success / error states.
 * `fetcher` must be stable (define it at module level or memoise it).
 */
export function useApiResource<T>(fetcher: (signal: AbortSignal) => Promise<T>) {
  const [state, setState] = useState<ResourceState<T>>({ status: 'loading', data: undefined, error: undefined })
  const [reloadToken, setReloadToken] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    setState({ status: 'loading', data: undefined, error: undefined })
    fetcher(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setState({ status: 'success', data, error: undefined })
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return
        const error = err instanceof ApiError ? err : new ApiError(String(err), 'network')
        setState({ status: 'error', data: undefined, error })
      })
    return () => controller.abort()
  }, [fetcher, reloadToken])

  const reload = useCallback(() => setReloadToken((n) => n + 1), [])
  return { ...state, reload }
}
