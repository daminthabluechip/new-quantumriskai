import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { ApiError } from '../api/client'
import { getHealth } from '../api/endpoints'
import type { HealthResponse } from '../api/types'

export type ConnectionState = 'checking' | 'connected' | 'degraded' | 'unreachable'

export interface BackendStatus {
  state: ConnectionState
  health?: HealthResponse
  error?: ApiError
  lastChecked?: Date
  latencyMs?: number
  refresh: () => void
}

const BackendStatusContext = createContext<BackendStatus | null>(null)

const POLL_INTERVAL_MS = 30_000

/** Polls the real backend /health endpoint and shares the result app-wide. */
export function BackendStatusProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Omit<BackendStatus, 'refresh'>>({ state: 'checking' })
  const inFlight = useRef<AbortController | null>(null)

  const check = useCallback(async () => {
    inFlight.current?.abort()
    const controller = new AbortController()
    inFlight.current = controller
    setStatus((prev) => ({ ...prev, state: prev.health || prev.error ? prev.state : 'checking' }))
    const started = performance.now()
    try {
      const health = await getHealth(controller.signal)
      if (controller.signal.aborted) return
      setStatus({
        state: health.status === 'ok' ? 'connected' : 'degraded',
        health,
        lastChecked: new Date(),
        latencyMs: Math.round(performance.now() - started),
      })
    } catch (err) {
      if (controller.signal.aborted) return
      setStatus({
        state: 'unreachable',
        error: err instanceof ApiError ? err : new ApiError(String(err), 'network'),
        lastChecked: new Date(),
      })
    }
  }, [])

  useEffect(() => {
    void check()
    const timer = setInterval(() => void check(), POLL_INTERVAL_MS)
    return () => {
      clearInterval(timer)
      inFlight.current?.abort()
    }
  }, [check])

  const refresh = useCallback(() => void check(), [check])

  return <BackendStatusContext.Provider value={{ ...status, refresh }}>{children}</BackendStatusContext.Provider>
}

export function useBackendStatus(): BackendStatus {
  const ctx = useContext(BackendStatusContext)
  if (!ctx) throw new Error('useBackendStatus must be used inside BackendStatusProvider')
  return ctx
}
