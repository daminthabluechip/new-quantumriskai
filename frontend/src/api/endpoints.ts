import { apiGet, apiPost } from './client'
import type {
  CatalogResponse,
  EngineExample,
  EngineRequest,
  EngineResponse,
  HealthResponse,
  VersionResponse,
} from './types'

export const getHealth = (signal?: AbortSignal) => apiGet<HealthResponse>('/health', { signal })
export const getVersion = (signal?: AbortSignal) => apiGet<VersionResponse>('/version', { signal })
export const getCatalog = (signal?: AbortSignal) => apiGet<CatalogResponse>('/catalog', { signal })
export const getEngineExample = (signal?: AbortSignal) => apiGet<EngineExample>('/engine/example', { signal })
export const evaluateEngine = (request: EngineRequest, signal?: AbortSignal) =>
  apiPost<EngineResponse>('/engine/evaluate', request, { signal })
