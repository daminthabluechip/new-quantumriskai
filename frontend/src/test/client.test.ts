import { describe, expect, it, vi } from 'vitest'
import { API_BASE_URL, ApiError, apiGet, apiPost, apiUrl } from '../api/client'
import { jsonResponse } from './utils'

describe('api client', () => {
  it('builds versioned URLs against the configured base URL', () => {
    expect(apiUrl('/health')).toBe(`${API_BASE_URL}/api/v1/health`)
    expect(apiUrl('health')).toBe(`${API_BASE_URL}/api/v1/health`)
  })

  it('returns parsed JSON on success', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({ status: 'ok' })))
    await expect(apiGet('/health')).resolves.toEqual({ status: 'ok' })
  })

  it('turns the backend error envelope into an ApiError', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => jsonResponse({ error: { code: 'not_found', message: 'Not Found', request_id: 'r1' } }, 404)),
    )
    const error = await apiGet('/nope').catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ kind: 'http', status: 404, code: 'not_found', requestId: 'r1', message: 'Not Found' })
  })

  it('reports network failures clearly', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('Failed to fetch'))))
    await expect(apiGet('/health')).rejects.toMatchObject({ kind: 'network' })
  })

  it('reports invalid JSON as a parse error', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('<html>', { status: 200 })))
    await expect(apiGet('/health')).rejects.toMatchObject({ kind: 'parse' })
  })

  it('times out slow requests', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(
        (_url: string, init?: RequestInit) =>
          new Promise<Response>((_resolve, reject) => {
            init?.signal?.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')))
          }),
      ),
    )
    await expect(apiGet('/health', { timeoutMs: 20 })).rejects.toMatchObject({ kind: 'timeout' })
  })
})

describe('api client: POST', () => {
  it('sends the body as JSON with a JSON content type and returns the parsed reply', async () => {
    const fetchMock = vi.fn(async () => jsonResponse({ ok: true }))
    vi.stubGlobal('fetch', fetchMock)
    await expect(apiPost('/engine/evaluate', { threshold: 5 })).resolves.toEqual({ ok: true })
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit]
    expect(url).toBe(apiUrl('/engine/evaluate'))
    expect(init.method).toBe('POST')
    expect(init.body).toBe('{"threshold":5}')
    expect(init.headers).toMatchObject({ 'Content-Type': 'application/json' })
  })

  it('turns a refusal into an ApiError with the engine message', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => jsonResponse({ error: { code: 'invalid_engine_input', message: 'cells: too many', request_id: 'r2' } }, 422)),
    )
    await expect(apiPost('/engine/evaluate', {})).rejects.toMatchObject({
      kind: 'http', status: 422, code: 'invalid_engine_input', message: 'cells: too many', requestId: 'r2',
    })
  })

  it('does not send a body or a content type for GET', async () => {
    const fetchMock = vi.fn(async () => jsonResponse({}))
    vi.stubGlobal('fetch', fetchMock)
    await apiGet('/health')
    const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit]
    expect(init.method).toBe('GET')
    expect(init.body).toBeUndefined()
    expect(init.headers).not.toHaveProperty('Content-Type')
  })
})
