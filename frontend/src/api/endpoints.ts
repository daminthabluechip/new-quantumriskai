import { apiGet, apiPost } from './client'
import type {
  CatalogResponse,
  DemoModel,
  DemoReference,
  DemoRun,
  DemoRunRequest,
  DemoRunRow,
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

export const getDemoModel = (signal?: AbortSignal) => apiGet<DemoModel>('/demo/model', { signal })
export const getDemoReference = (signal?: AbortSignal) => apiGet<DemoReference>('/demo/reference', { signal, timeoutMs: 60_000 })
export const getDemoRuns = (signal?: AbortSignal) => apiGet<DemoRunRow[]>('/demo/runs', { signal })
export const getDemoRun = (runId: string, signal?: AbortSignal) =>
  apiGet<DemoRun>(`/demo/runs/${encodeURIComponent(runId)}`, { signal, timeoutMs: 60_000 })
/** A run can take up to a minute: the engine really runs it. */
export const startDemoRun = (request: DemoRunRequest, signal?: AbortSignal) =>
  apiPost<DemoRun>('/demo/runs', request, { signal, timeoutMs: 180_000 })
