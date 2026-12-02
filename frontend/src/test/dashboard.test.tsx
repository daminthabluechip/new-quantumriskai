import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { HEALTH_OK, jsonResponse, mockApi, renderApp } from './utils'

describe('dashboard backend connection', () => {
  it('shows connected status from the real health endpoint response', async () => {
    const fetchMock = mockApi()
    renderApp('/')
    const card = screen.getByTestId('backend-connection-card')
    expect(await within(card).findByText('API connected')).toBeInTheDocument()
    expect(within(card).getByText('QuantumRisk AI API')).toBeInTheDocument()
    expect(within(card).getByText('Risk engine')).toBeInTheDocument()
    expect(within(card).getByText(/five risk targets can be evaluated on synthetic distributions/)).toBeInTheDocument()
    expect(within(screen.getByTestId('backend-status-pill')).getByText('API connected')).toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith('/api/v1/health'))).toBe(true)
  })

  it('shows unreachable status when the backend cannot be contacted', async () => {
    mockApi({
      '/api/v1/health': () => {
        throw new TypeError('Failed to fetch')
      },
    })
    renderApp('/')
    const card = screen.getByTestId('backend-connection-card')
    expect(await within(card).findByText('API unreachable')).toBeInTheDocument()
    expect(within(card).getByRole('alert')).toHaveTextContent(/Is the backend running\?/)
  })

  it('re-checks the backend when "Check now" is pressed', async () => {
    const fetchMock = mockApi()
    renderApp('/')
    await within(screen.getByTestId('backend-connection-card')).findByText('API connected')
    const healthCalls = () => fetchMock.mock.calls.filter(([url]) => String(url).endsWith('/api/v1/health')).length
    const before = healthCalls()
    await userEvent.click(screen.getByRole('button', { name: 'Check now' }))
    expect(healthCalls()).toBe(before + 1)
  })

  it('shows degraded status when the API reports degraded', async () => {
    mockApi({ '/api/v1/health': () => jsonResponse({ ...HEALTH_OK, status: 'degraded' }) })
    renderApp('/')
    expect(await within(screen.getByTestId('backend-connection-card')).findByText('API degraded')).toBeInTheDocument()
  })

  it('recovers when the backend comes back and the user re-checks', async () => {
    let up = false
    mockApi({
      '/api/v1/health': () => {
        if (!up) throw new TypeError('Failed to fetch')
        return jsonResponse(HEALTH_OK)
      },
    })
    renderApp('/')
    const card = screen.getByTestId('backend-connection-card')
    await within(card).findByText('API unreachable')
    up = true
    await userEvent.click(within(card).getByRole('button', { name: 'Retry' }))
    expect(await within(card).findByText('API connected')).toBeInTheDocument()
  })

  it('shows KPI values from the catalog, not mock numbers', async () => {
    mockApi()
    renderApp('/')
    const kpis = screen.getByRole('region', { name: 'Project status indicators' })
    expect(await within(kpis).findByText('0 / 5')).toBeInTheDocument()
    expect(within(kpis).getByText('0 / 2')).toBeInTheDocument()
  })

  it('labels the illustrative chart as demonstration data', async () => {
    mockApi()
    renderApp('/')
    const banners = await screen.findAllByRole('note', { name: 'Demonstration data notice' })
    expect(banners.length).toBeGreaterThan(0)
    expect(banners[0]).toHaveTextContent('DEMO DATA')
    expect(banners[0]).toHaveTextContent(/Demonstration data only/)
    expect(banners[0]).toHaveTextContent(/Not an ADB benchmark result/)
  })

  it('marks benchmark reproduction as blocked', async () => {
    mockApi()
    renderApp('/')
    const kpis = screen.getByRole('region', { name: 'Project status indicators' })
    expect(await within(kpis).findByText('Blocked')).toBeInTheDocument()
    expect(within(kpis).getByText(/pending official ADB materials/)).toBeInTheDocument()
  })
})

describe('results page', () => {
  it('shows risk targets as not computed and labels the preview chart as mock', async () => {
    mockApi()
    renderApp('/results')
    expect(await screen.findByText('E[L]')).toBeInTheDocument()
    expect(screen.getByText('Not computed')).toBeInTheDocument()
    expect(screen.getByRole('note', { name: 'Demonstration data notice' })).toHaveTextContent('DEMO DATA')
  })

  it('shows an error state with retry when the catalog fails', async () => {
    mockApi({
      '/api/v1/catalog': () =>
        jsonResponse({ error: { code: 'internal_error', message: 'An unexpected error occurred.', request_id: 'abc' } }, 500),
    })
    renderApp('/results')
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('An unexpected error occurred.')
    expect(alert).toHaveTextContent('Request ID abc')
    expect(within(alert).getByRole('button', { name: 'Retry' })).toBeInTheDocument()
  })
})
