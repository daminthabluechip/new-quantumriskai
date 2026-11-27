/** Response types mirroring backend/app/schemas. Keep in sync with the OpenAPI schema. */

export type ComponentState = 'ok' | 'unavailable' | 'not_configured' | 'not_implemented'

export interface ComponentStatus {
  name: string
  status: ComponentState
  detail: string | null
}

export interface HealthResponse {
  status: 'ok' | 'degraded'
  service: string
  environment: string
  version: string
  timestamp: string
  uptime_seconds: number
  components: ComponentStatus[]
}

export interface VersionResponse {
  name: string
  app_version: string
  api_version: string
  python_version: string
  dependencies: Record<string, string | null>
}

export type ImplementationStatus = 'not_started' | 'in_progress' | 'implemented'

export interface ModuleOut {
  id: string
  name: string
  priority: string
  implementation_status: ImplementationStatus
}

export interface ScenarioOut {
  key: string
  name: string
  definition_status: 'pending_official_material' | 'defined'
  note: string
}

export interface RiskTargetOut {
  key: string
  code: string
  name: string
  definition: string
  interpretation: string
  implementation_status: ImplementationStatus
}

export interface BenchmarkConfigOut {
  countries: string[]
  principal_per_country_usd: number
  earthquake_component_usd: number
  precipitation_component_usd: number
  term_years: number
  notes: string[]
  missing: string[]
}

export interface CatalogResponse {
  source: string
  modules: ModuleOut[]
  scenarios: ScenarioOut[]
  risk_targets: RiskTargetOut[]
  benchmark: BenchmarkConfigOut
}
