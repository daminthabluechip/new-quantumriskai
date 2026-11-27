import { render } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { vi } from 'vitest'
import { routes } from '../app/routes'
import type { CatalogResponse, HealthResponse, VersionResponse } from '../api/types'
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
      status: 'not_implemented',
      detail: 'Mathematical engine not implemented. ADB benchmark reproduction blocked pending official materials.',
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
