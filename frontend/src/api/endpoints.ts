import { apiGet } from './client'
import type { CatalogResponse, HealthResponse, VersionResponse } from './types'

export const getHealth = (signal?: AbortSignal) => apiGet<HealthResponse>('/health', { signal })
export const getVersion = (signal?: AbortSignal) => apiGet<VersionResponse>('/version', { signal })
export const getCatalog = (signal?: AbortSignal) => apiGet<CatalogResponse>('/catalog', { signal })
