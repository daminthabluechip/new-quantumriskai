import { render } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { vi } from 'vitest'
import { routes } from '../app/routes'
import type {
  CatalogResponse,
  EngineExample,
  EngineRequest,
  EngineResponse,
  EngineTargetResult,
  HealthResponse,
  VersionResponse,
} from '../api/types'
import { BackendStatusProvider } from '../context/BackendStatusContext'

export const HEALTH_OK: HealthResponse = {
  status: 'ok',
  service: 'QuantumRisk AI API',
  environment: 'test',
  version: '0.1.0',
  timestamp: '2026-11-27T10:00:00Z',
  uptime_seconds: 42,
  components: [
    { name: 'api', status: 'ok', detail: null },
    { name: 'scientific_stack', status: 'ok', detail: 'numpy, scipy, pandas importable' },
    {
      name: 'risk_engine',
      status: 'ok',
      detail:
        'Engine 0.1.0: the five risk targets can be evaluated on synthetic distributions supplied by the caller. ADB benchmark reproduction is blocked pending official materials; estimators and experiments are not exposed.',
    },
    { name: 'database', status: 'not_configured', detail: 'PostgreSQL not configured.' },
  ],
}

export const VERSION_OK: VersionResponse = {
  name: 'QuantumRisk AI API',
  app_version: '0.1.0',
  api_version: 'v1',
  python_version: '3.13.7',
  dependencies: { fastapi: '0.165.0', numpy: '2.5.5', scipy: '1.18.1', pandas: '3.1.1' },
}

export const CATALOG_OK: CatalogResponse = {
  source: 'spec',
  modules: [
    { id: 'M1', name: 'Data ingestion', priority: 'MVP', implementation_status: 'not_started' },
    { id: 'M5', name: 'Quantum-inspired engine', priority: 'MVP research', implementation_status: 'not_started' },
    { id: 'M9', name: 'Web dashboard', priority: 'Phase 2', implementation_status: 'in_progress' },
  ],
  scenarios: ['base', 'independent', 'common_shock', 'rain_stress', 'rain_cover'].map((key) => ({
    key,
    name: key,
    definition_status: 'pending_official_material' as const,
    note: 'pending',
  })),
  risk_targets: [
    { key: 'expected_loss', code: 'R1', name: 'Expected principal loss', definition: 'E[L]', interpretation: 'x', implementation_status: 'not_started' },
  ],
  benchmark: {
    countries: ['Kyrgyz Republic', 'Tajikistan'],
    principal_per_country_usd: 80_000_000,
    earthquake_component_usd: 70_000_000,
    precipitation_component_usd: 10_000_000,
    term_years: 3,
    notes: ['Stepwise earthquake payouts.'],
    missing: ['Threshold T (G08)'],
  },
}

/**
 * A made-up request and response for the worked example. The response values are deliberately NOT what the real
 * engine returns for this request, so a test fails if the page ever calculates a value instead of showing the API's.
 */
export const EXAMPLE_REQUEST: EngineRequest = {
  unit: { currency: 'XTS', value: '1' },
  term_years: 1,
  bonds: [
    { name: 'A', principal: 10 },
    { name: 'B', principal: 10 },
  ],
  threshold: 10,
  cells: [
    { first_loss: 0, second_loss: 0, probability: 0.81 },
    { first_loss: 0, second_loss: 10, probability: 0.09 },
    { first_loss: 10, second_loss: 0, probability: 0.09 },
    { first_loss: 10, second_loss: 10, probability: 0.01 },
  ],
  omitted_mass: 0,
  source: 'synthetic worked example',
  synthetic: true,
}

export function targetResult(key: string, overrides: Partial<EngineTargetResult> = {}): EngineTargetResult {
  const base: Record<string, Pick<EngineTargetResult, 'code' | 'name' | 'definition' | 'quantity'>> = {
    expected_loss: { code: 'R1', name: 'Expected principal loss', definition: 'E[L]', quantity: 'money_counts' },
    joint_attachment: { code: 'R2', name: 'Joint attachment probability', definition: 'P(L1 > 0 and L2 > 0)', quantity: 'probability' },
    exceedance: { code: 'R3', name: 'Portfolio exceedance probability', definition: 'P(L > T)', quantity: 'probability' },
    stop_loss: { code: 'R4', name: 'Expected stop-loss', definition: 'E[max(L − T, 0)]', quantity: 'money_counts' },
    both_exhausted: { code: 'R5', name: 'Both bonds exhausted', definition: 'P(L1 = P1 and L2 = P2)', quantity: 'probability' },
  }
  return {
    key, ...base[key]!, status: 'evaluated', value: 0, lower: 0, upper: 0, unit: null, omitted_mass_used: 0,
    reason: null, notes: [], ...overrides,
  }
}

export function engineResponse(results: EngineTargetResult[], threshold: number | null = 10): EngineResponse {
  return {
    model_version: '0.1.0', source: 'synthetic worked example', synthetic: true, term_years: 1, unit: '1 XTS', threshold,
    input_hash: 'a'.repeat(64), seal: 'b'.repeat(64), results,
    assumptions: ['Evaluated on the supplied joint loss distribution exactly as given; probabilities are never rescaled.'],
    bounds_note: 'Lower and upper are truncation bounds from probability that the distribution does not list. They are not confidence intervals. A bounded result has no single value.',
    use: 'Decision support only. Not a guaranteed payout.',
  }
}

export const EXAMPLE_RESPONSE = engineResponse([
  targetResult('expected_loss', { value: 3.5, lower: 3.5, upper: 3.5, unit: '1 XTS' }),
  targetResult('joint_attachment', { value: 0.5, lower: 0.5, upper: 0.5 }),
  targetResult('exceedance', { value: 0.0123, lower: 0.0123, upper: 0.0123 }),
  targetResult('stop_loss', { value: 0.1, lower: 0.1, upper: 0.1, unit: '1 XTS' }),
  targetResult('both_exhausted', { value: 0.01, lower: 0.01, upper: 0.01 }),
])

export const EXAMPLE_OK: EngineExample = {
  description: 'A made-up distribution of two independent bonds. It is not the ADB model.',
  request: EXAMPLE_REQUEST,
  response: EXAMPLE_RESPONSE,
}

type Route = Record<string, () => Response | Promise<Response>>

export function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', 'X-Request-ID': 'test-req' },
  })
}

/** Stubs global fetch; `overrides` maps an API path suffix to a response factory. */
export function mockApi(overrides: Route = {}) {
  const routesByPath: Route = {
    '/api/v1/health': () => jsonResponse(HEALTH_OK),
    '/api/v1/version': () => jsonResponse(VERSION_OK),
    '/api/v1/catalog': () => jsonResponse(CATALOG_OK),
    '/api/v1/engine/example': () => jsonResponse(EXAMPLE_OK),
    '/api/v1/engine/evaluate': () => jsonResponse(EXAMPLE_RESPONSE),
    ...overrides,
  }
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
    const match = Object.keys(routesByPath).find((path) => url.endsWith(path))
    if (!match) return jsonResponse({ error: { code: 'not_found', message: 'Not Found' } }, 404)
    return routesByPath[match]!()
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

export function renderApp(path = '/') {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  return render(
    <BackendStatusProvider>
      <RouterProvider router={router} />
    </BackendStatusProvider>,
  )
}
