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

/** The risk engine (backend/app/schemas/engine.py). Values come from the engine; the browser never calculates them. */
export interface EngineBond {
  name: string
  principal: number
}

export interface EngineRequest {
  unit: { currency: string; value: string }
  term_years: number
  bonds: [EngineBond, EngineBond]
  threshold: number | null
  cells: { first_loss: number; second_loss: number; probability: number }[]
  omitted_mass: number
  source: string
  synthetic: true
}

export type TargetStatus = 'evaluated' | 'bounded' | 'not_computed'

export interface EngineTargetResult {
  key: string
  code: string
  name: string
  definition: string
  quantity: 'probability' | 'money_counts'
  status: TargetStatus
  value: number | null
  lower: number | null
  upper: number | null
  unit: string | null
  omitted_mass_used: number | null
  reason: string | null
  notes: string[]
}

export interface EngineResponse {
  model_version: string
  source: string
  synthetic: boolean
  term_years: number
  unit: string
  threshold: number | null
  input_hash: string
  seal: string
  results: EngineTargetResult[]
  assumptions: string[]
  bounds_note: string
  use: string
}

export interface EngineExample {
  description: string
  request: EngineRequest
  response: EngineResponse
}

/** The demonstration (backend/app/schemas/demo.py). Every number comes from the engine. */
export type DemoMethodKey = 'monte_carlo' | 'scrambled_sobol' | 'stratified' | 'importance' | 'tensor_train'
export type Quantity = 'probability' | 'money_counts'

export interface DemoMethod {
  key: DemoMethodKey
  label: string
  plain: string
  kind: 'classical' | 'quantum_inspired'
}

export interface DemoModel {
  title: string
  description: string
  synthetic: boolean
  unit: string
  bonds: { name: string; principal: number }[]
  threshold: number
  term_years: number
  exposures: number
  exposure_levels: number[]
  loss_caps: number[]
  regimes: { name: string; weight: number; plain: string }[]
  methods: DemoMethod[]
  budgets: number[]
  replicates_min: number
  replicates_max: number
  replicates_default: number
  default_seed: number
  not_included: string[]
}

export interface DemoReferenceTarget {
  key: string
  code: string
  name: string
  definition: string
  quantity: Quantity
  status: string
  lower: number | null
  upper: number | null
}

export interface DemoReference {
  run_id: string
  manifest_sha256: string
  targets: DemoReferenceTarget[]
  truncation_bound: number
  synthetic: boolean
  use: string
}

export interface DemoRunRequest {
  method: DemoMethodKey
  samples: number
  replicates: number
  seed: number
}

export interface DemoTargetSummary {
  key: string
  code: string
  name: string
  definition: string
  quantity: Quantity
  estimate: number | null
  interval: { lower: number; upper: number; confidence_level: number; method: string } | null
  replicate_estimates: (number | null)[]
  reference_status: string
  reference_lower: number | null
  reference_upper: number | null
  bias: number | null
  rmse: number | null
  interval_vs_reference: string | null
}

export interface DemoRun {
  run_id: string
  reference_run_id: string
  created_utc: string
  title: string
  method_key: DemoMethodKey
  method_label: string
  samples_per_replicate: number
  replicates: number
  seed: number
  threshold: number
  unit: string
  targets: DemoTargetSummary[]
  cost: {
    wall_seconds: number
    peak_memory_bytes: number
    simulations_drawn: number
    probability_queries: number
    training_queries: number
  }
  verified: boolean
  manifest_sha256: string
  reference_manifest_sha256: string
  commit: string | null
  uncommitted_changes: boolean
  synthetic: boolean
  model_status: string
  assumptions: string[]
  data_sources: string[]
  engine_version: string
  use: string
}

export interface DemoRunRow {
  run_id: string
  verified: boolean
  created_utc: string | null
  method_key: DemoMethodKey | null
  method_label: string | null
  samples_per_replicate: number | null
  replicates: number | null
  seed: number | null
  wall_seconds: number | null
  synthetic: boolean | null
  manifest_sha256: string | null
}
