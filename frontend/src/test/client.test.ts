import { describe, expect, it, vi } from 'vitest'
import { API_BASE_URL, ApiError, apiGet, apiUrl } from '../api/client'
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
