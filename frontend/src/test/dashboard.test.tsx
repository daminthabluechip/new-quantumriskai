import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { HEALTH_OK, jsonResponse, mockApi, renderApp } from './utils'

describe('connection status', () => {
  it('shows Connected when the backend is healthy', async () => {
    mockApi()
    renderApp('/')
    expect(await within(screen.getByTestId('backend-status-pill')).findByText('Connected')).toBeInTheDocument()
  })

  it('shows Not connected when the backend cannot be reached', async () => {
    mockApi({
      '/api/v1/health': () => {
        throw new TypeError('Failed to fetch')
      },
    })
    renderApp('/')
    expect(await within(screen.getByTestId('backend-status-pill')).findByText('Not connected')).toBeInTheDocument()
  })

  it('shows Limited when the backend reports a problem', async () => {
    mockApi({ '/api/v1/health': () => jsonResponse({ ...HEALTH_OK, status: 'degraded' }) })
    renderApp('/')
    expect(await within(screen.getByTestId('backend-status-pill')).findByText('Limited')).toBeInTheDocument()
  })
})

describe('home page', () => {
  it('guides the visitor through five steps', async () => {
    mockApi()
    renderApp('/')
    const steps = within(await screen.findByRole('region', { name: 'Try the demonstration' })).getAllByRole('link')
    expect(steps.map((s) => s.getAttribute('href'))).toEqual(['/example', '/simulation', '/experiments', '/results', '/reports'])
    expect(steps.map((s) => s.textContent)).toEqual([
      '1. See how it worksA small example with two bonds, explained step by step.',
      '2. Run a testPick a method and press Run.',
      '3. Look at past runsEvery run you make is saved.',
      '4. Compare with the exact answersSee how close each run got.',
      '5. Make a reportPrint it or download the numbers.',
    ])
  })

  it('says in two short lines that the numbers are invented and are not a guaranteed payout', async () => {
    mockApi()
    renderApp('/')
    expect(await screen.findByText('Every number here comes from an invented example, not from real data.')).toBeInTheDocument()
    expect(screen.getByText('Results are for analysis only. They are not a guaranteed payout.')).toBeInTheDocument()
  })

  it('shows no developer details, roadmap or placeholder chart', async () => {
    mockApi()
    renderApp('/')
    await screen.findByRole('heading', { level: 1, name: 'Home' })
    for (const text of [/Backend connection/, /Roadmap/, /Phase 0/, /Environment/, /Chart layout preview/, /pending official/, /Local development/]) {
      expect(screen.queryByText(text)).not.toBeInTheDocument()
    }
    expect(screen.queryByRole('note')).not.toBeInTheDocument()
  })
})

describe('results page', () => {
  it('shows the exact answers, not placeholders, and no demonstration-data chart', async () => {
    mockApi()
    renderApp('/results')
    expect(await screen.findByTestId('reference-expected_loss')).toBeInTheDocument()
    expect(screen.queryByText('Not computed')).not.toBeInTheDocument()
    expect(screen.queryByRole('note', { name: 'Demonstration data notice' })).not.toBeInTheDocument()
  })

  it('shows an error state with retry when the exact answers cannot be loaded', async () => {
    mockApi({
      '/api/v1/demo/reference': () =>
        jsonResponse({ error: { code: 'internal_error', message: 'An unexpected error occurred.', request_id: 'abc' } }, 500),
    })
    renderApp('/results')
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('An unexpected error occurred.')
    expect(alert).toHaveTextContent('Request ID abc')
    expect(within(alert).getByRole('button', { name: 'Retry' })).toBeInTheDocument()
  })
})
