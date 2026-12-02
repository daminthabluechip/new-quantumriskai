/**
 * Minimal fetch-based API client.
 *
 * All errors are normalised into ApiError so pages can show a consistent
 * error state. The backend error envelope is
 * {"error": {"code", "message", "details", "request_id"}}.
 */

const DEFAULT_BASE_URL = 'http://localhost:8000'
export const API_PREFIX = '/api/v1'
const DEFAULT_TIMEOUT_MS = 8000

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || DEFAULT_BASE_URL).replace(/\/+$/, '')

export type ApiErrorKind = 'network' | 'timeout' | 'http' | 'parse' | 'aborted'

export class ApiError extends Error {
  readonly kind: ApiErrorKind
  readonly status?: number
  readonly code?: string
  readonly requestId?: string

  constructor(
    message: string,
    kind: ApiErrorKind,
    options: { status?: number; code?: string; requestId?: string } = {},
  ) {
    super(message)
    this.name = 'ApiError'
    this.kind = kind
    this.status = options.status
    this.code = options.code
    this.requestId = options.requestId
  }
}

interface ErrorEnvelope {
  error?: { code?: string; message?: string; request_id?: string | null }
}

export interface RequestOptions {
  signal?: AbortSignal
  timeoutMs?: number
}

export function apiUrl(path: string): string {
  return `${API_BASE_URL}${API_PREFIX}${path.startsWith('/') ? path : `/${path}`}`
}

export function apiGet<T>(path: string, options: RequestOptions = {}): Promise<T> {
  return apiRequest<T>('GET', path, undefined, options)
}

/** POST a JSON body. Used only to ask the backend to calculate; nothing is calculated in the browser. */
export function apiPost<T>(path: string, body: unknown, options: RequestOptions = {}): Promise<T> {
  return apiRequest<T>('POST', path, body, options)
}

async function apiRequest<T>(method: 'GET' | 'POST', path: string, body: unknown, options: RequestOptions): Promise<T> {
  const controller = new AbortController()
  let timedOut = false
  const timer = setTimeout(() => {
    timedOut = true
    controller.abort()
  }, options.timeoutMs ?? DEFAULT_TIMEOUT_MS)

  const onExternalAbort = () => controller.abort()
  if (options.signal?.aborted) controller.abort()
  options.signal?.addEventListener('abort', onExternalAbort, { once: true })

  let response: Response
  try {
    response = await fetch(apiUrl(path), {
      method,
      headers: body === undefined ? { Accept: 'application/json' } : { Accept: 'application/json', 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    })
  } catch (cause) {
    if (timedOut) throw new ApiError('The API did not respond in time.', 'timeout')
    if (controller.signal.aborted) throw new ApiError('Request cancelled.', 'aborted')
    throw new ApiError(
      `Cannot reach the API at ${API_BASE_URL}. Is the backend running?`,
      'network',
      { code: cause instanceof Error ? cause.name : undefined },
    )
  } finally {
    clearTimeout(timer)
    options.signal?.removeEventListener('abort', onExternalAbort)
  }

  const requestId = response.headers.get('X-Request-ID') ?? undefined

  if (!response.ok) {
    let envelope: ErrorEnvelope | undefined
    try {
      envelope = (await response.json()) as ErrorEnvelope
    } catch {
      envelope = undefined
    }
    throw new ApiError(envelope?.error?.message ?? `Request failed with status ${response.status}.`, 'http', {
      status: response.status,
      code: envelope?.error?.code,
      requestId: envelope?.error?.request_id ?? requestId,
    })
  }

  try {
    return (await response.json()) as T
  } catch {
    throw new ApiError('The API returned a response that is not valid JSON.', 'parse', {
      status: response.status,
      requestId,
    })
  }
}
