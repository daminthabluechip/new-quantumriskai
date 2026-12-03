import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { EngineRequest } from '../api/types'
import { engineResponse, EXAMPLE_REQUEST, jsonResponse, mockApi, renderApp, targetResult } from './utils'

const answer = (key: string) => screen.getByTestId(`answer-${key}`)
const answers = () => within(screen.getByRole('region', { name: 'The five answers' }))

/** The request bodies sent to the evaluate endpoint, in order. */
function evaluateBodies(fetchMock: ReturnType<typeof mockApi>): EngineRequest[] {
  const calls = fetchMock.mock.calls as unknown as [RequestInfo | URL, RequestInit | undefined][]
  return calls
    .filter(([url, init]) => String(url).endsWith('/engine/evaluate') && init?.method === 'POST')
    .map(([, init]) => JSON.parse(String(init?.body)) as EngineRequest)
}

describe('worked example page: what the page says', () => {
  it('explains the situation in words, from the request the API returned', async () => {
    mockApi()
    renderApp('/example')
    expect(await screen.findByRole('heading', { level: 1, name: 'How it works' })).toBeInTheDocument()
    const situation = await screen.findByText(/Two bonds, A and B/)
    expect(situation).toHaveTextContent('Bond A can lose up to 10 units and bond B up to 10 units over 1 year')
    expect(situation).toHaveTextContent('The table shows what could happen and how likely each outcome is')
  })

  it('has no long notice; the top bar says it is sample data', async () => {
    mockApi()
    renderApp('/example')
    await screen.findByText(/Two bonds, A and B/)
    expect(screen.queryByRole('note')).not.toBeInTheDocument()
    expect(within(document.querySelector('header.sticky') as HTMLElement).getByText('Sample data')).toBeInTheDocument()
    expect(document.body.textContent).not.toMatch(/MADE-UP|risk engine|not typed in/)
  })
  it('lists every outcome with its chance as a percentage', async () => {
    mockApi()
    renderApp('/example')
    const table = await screen.findByRole('table', { name: /Every outcome that is listed/ })
    const rows = within(table).getAllByRole('row').slice(1)
    expect(rows.map((row) => row.textContent)).toEqual([
      'Neither bond loses anythingnothingnothing81%',
      'Only B loses somethingnothingeverything (10)9%',
      'Only A loses somethingeverything (10)nothing9%',
      'Both bonds lose everythingeverything (10)everything (10)1%',
    ])
  })

  it('has a glossary and a short note on how far to trust the numbers', async () => {
    mockApi()
    renderApp('/example')
    expect(await screen.findByText('Words used here')).toBeInTheDocument()
    expect(screen.getByText('The line (threshold)')).toBeInTheDocument()
    const trust = screen.getByText('4. About these numbers').closest('section')!
    expect(trust).toHaveTextContent('This is an invented example, not real data.')
    expect(trust).toHaveTextContent('Decision support only. Not a guaranteed payout.')
    expect(trust).toHaveTextContent('Software version')
    expect(trust).toHaveTextContent('synthetic worked example')
    expect(trust).toHaveTextContent('a'.repeat(64))
  })
})

describe('worked example page: the answers are the API values, only formatted', () => {
  it('shows each value exactly as the API gave it, never recalculated', async () => {
    mockApi()
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    // The mock values (3.5, 0.5, 0.0123, 0.1, 0.01) are not what the cells would give. The page must show the mock's.
    expect(answer('expected_loss')).toHaveTextContent('3.5 units')
    expect(answer('joint_attachment')).toHaveTextContent('50%')
    expect(answer('exceedance')).toHaveTextContent('1.23%')
    expect(answer('stop_loss')).toHaveTextContent('0.1 units')
    expect(answer('both_exhausted')).toHaveTextContent('1%')
  })

  it('writes one plain sentence for each answer', async () => {
    mockApi()
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    expect(screen.getByText('Over 1 year, the two bonds lose 3.5 units together on average.')).toBeInTheDocument()
    expect(screen.getByText('There is a 50% chance that both bonds lose something.')).toBeInTheDocument()
    expect(screen.getByText('There is a 1.23% chance that the total loss is more than 10 units.')).toBeInTheDocument()
    expect(
      screen.getByText('Counting every possible outcome, the part of the loss above 10 units averages 0.1 units.'),
    ).toBeInTheDocument()
    expect(screen.getByText('There is a 1% chance that both bonds lose everything.')).toBeInTheDocument()
  })

  it('shows final answers with a text label, not only a colour', async () => {
    mockApi()
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    expect(answers().getAllByText('Final answer')).toHaveLength(5)
    expect(screen.getByRole('article', { name: 'R3: Portfolio exceedance probability' })).toBeInTheDocument()
  })

  it('does not show formulas or specification wording', async () => {
    mockApi()
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    expect(screen.queryByText('What is this called?')).not.toBeInTheDocument()
    expect(screen.queryByText('P(L > T)')).not.toBeInTheDocument()
    expect(document.body.textContent).not.toMatch(/specification/i)
  })
})

describe('worked example page: changing the inputs asks the engine again', () => {
  it('sends the new line to the backend and shows what comes back', async () => {
    const fetchMock = mockApi({
      '/api/v1/engine/evaluate': () =>
        jsonResponse(
          engineResponse(
            [
              targetResult('expected_loss', { value: 7, unit: '1 XTS', lower: 7, upper: 7 }),
              targetResult('joint_attachment', { value: 0.25, lower: 0.25, upper: 0.25 }),
              targetResult('exceedance', { value: 0.4, lower: 0.4, upper: 0.4 }),
              targetResult('stop_loss', { value: 2, unit: '1 XTS', lower: 2, upper: 2 }),
              targetResult('both_exhausted', { value: 0.2, lower: 0.2, upper: 0.2 }),
            ],
            5,
          ),
        ),
    })
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    const input = screen.getByLabelText(/The line \(threshold\)/)
    await userEvent.clear(input)
    await userEvent.type(input, '5')
    await userEvent.click(screen.getByRole('button', { name: 'Recalculate' }))

    await waitFor(() => expect(answer('exceedance')).toHaveTextContent('40%'))
    expect(evaluateBodies(fetchMock)).toEqual([{ ...EXAMPLE_REQUEST, threshold: 5 }])
    expect(answer('expected_loss')).toHaveTextContent('7 units')
    expect(screen.getByText('There is a 40% chance that the total loss is more than 5 units.')).toBeInTheDocument()
  })

  it('only allows a whole number of units for the line', async () => {
    mockApi()
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    const input = screen.getByLabelText(/The line \(threshold\)/)
    const button = screen.getByRole('button', { name: 'Recalculate' })
    for (const bad of ['', '-1', '2.5', 'abc']) {
      fireEvent.change(input, { target: { value: bad } })
      expect(button).toBeDisabled()
    }
    fireEvent.change(input, { target: { value: '0' } })
    expect(button).toBeEnabled()
  })

  it('hides the rarest outcome and sends its chance as unknown, then shows ranges', async () => {
    const bounded = (key: string, lower: number, upper: number, unit: string | null = null) =>
      targetResult(key, { status: 'bounded', value: null, lower, upper, unit, omitted_mass_used: 0.01 })
    const fetchMock = mockApi({
      '/api/v1/engine/evaluate': () =>
        jsonResponse(
          engineResponse([
            bounded('expected_loss', 1.8, 2, '1 XTS'),
            bounded('joint_attachment', 0, 0.01),
            bounded('exceedance', 0, 0.01),
            bounded('stop_loss', 0, 0.1, '1 XTS'),
            bounded('both_exhausted', 0, 0.01),
          ]),
        ),
    })
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    await userEvent.click(screen.getByRole('button', { name: 'Hide the rarest outcome' }))

    await waitFor(() => expect(answer('joint_attachment')).toHaveTextContent('0% to 1%'))
    const [body] = evaluateBodies(fetchMock)
    expect(body!.omitted_mass).toBe(0.01)
    expect(body!.cells).toEqual(EXAMPLE_REQUEST.cells.slice(0, 3))
    expect({ ...body!, cells: [], omitted_mass: 0 }).toEqual({ ...EXAMPLE_REQUEST, cells: [], omitted_mass: 0 })
    expect(answer('expected_loss')).toHaveTextContent('1.8 units to 2 units')
    expect(answers().getAllByText('Only a range')).toHaveLength(5)
    expect(answers().queryByText('Final answer')).not.toBeInTheDocument()
    expect(
      screen.getAllByText(/There is no single answer, because 1% of the chances are not listed/)[0],
    ).toBeInTheDocument()
    expect(screen.getByText(/Not listed: we do not know what happens in this part/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Hide the rarest outcome' })).toBeDisabled()
  })

  it('can remove the line, and the answers that need it say so', async () => {
    const fetchMock = mockApi({
      '/api/v1/engine/evaluate': () =>
        jsonResponse(
          engineResponse(
            [
              targetResult('expected_loss', { value: 2, unit: '1 XTS', lower: 2, upper: 2 }),
              targetResult('joint_attachment', { value: 0.01, lower: 0.01, upper: 0.01 }),
              targetResult('exceedance', {
                status: 'not_computed', value: null, lower: null, upper: null, omitted_mass_used: null,
                reason: 'threshold T not supplied (MI-26)',
              }),
              targetResult('stop_loss', {
                status: 'not_computed', value: null, lower: null, upper: null, omitted_mass_used: null,
                reason: 'threshold T not supplied (MI-26)',
              }),
              targetResult('both_exhausted', { value: 0.01, lower: 0.01, upper: 0.01 }),
            ],
            null,
          ),
        ),
    })
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    await userEvent.click(screen.getByRole('button', { name: 'Remove the line' }))

    await waitFor(() => expect(answers().getAllByText('Not calculated')).toHaveLength(2))
    expect(evaluateBodies(fetchMock)[0]!.threshold).toBeNull()
    expect(screen.getAllByText(/This answer needs a line \(threshold\)/)).toHaveLength(2)
    expect(answer('exceedance')).toHaveTextContent('—')
    expect(screen.getByRole('button', { name: 'Remove the line' })).toBeDisabled()
  })

  it('goes back to the original example without asking the engine again', async () => {
    const fetchMock = mockApi()
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    await userEvent.click(screen.getByRole('button', { name: 'Hide the rarest outcome' }))
    await waitFor(() => expect(evaluateBodies(fetchMock)).toHaveLength(1))
    await userEvent.click(screen.getByRole('button', { name: 'Back to the original' }))
    await waitFor(() => expect(screen.queryByText(/Not listed/)).not.toBeInTheDocument())
    expect(evaluateBodies(fetchMock)).toHaveLength(1)
    expect(answer('expected_loss')).toHaveTextContent('3.5 units')
    expect(screen.getByRole('button', { name: 'Back to the original' })).toBeDisabled()
  })
})

describe('worked example page: more things a reader needs to see', () => {
  it('tells the reader when some chances are unknown', async () => {
    mockApi()
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    expect(screen.queryByText(/of the chances are now unknown/)).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Hide the rarest outcome' }))
    expect(await screen.findByText('1% of the chances are now unknown, so some answers can only be a range.')).toBeInTheDocument()
  })

  it('shows the labels of the newest answer, not the first one', async () => {
    const newest = { ...engineResponse([targetResult('expected_loss', { value: 9, unit: '1 XTS', lower: 9, upper: 9 })]), model_version: '9.9.9' }
    mockApi({ '/api/v1/engine/evaluate': () => jsonResponse(newest) })
    renderApp('/example')
    const trust = () => screen.getByText('4. About these numbers').closest('section')!
    await screen.findByText('4. About these numbers')
    expect(trust()).toHaveTextContent('Software version0.1.0')
    await userEvent.click(screen.getByRole('button', { name: 'Remove the line' }))
    await waitFor(() => expect(trust()).toHaveTextContent('Software version9.9.9'))
    expect(trust()).toHaveTextContent('It is not a forecast')
  })

  it('says "unit" for one and "units" for more than one', async () => {
    mockApi({ '/api/v1/engine/evaluate': () => jsonResponse(engineResponse([targetResult('exceedance', { value: 0.3 })], 1)) })
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    const input = screen.getByLabelText(/The line \(threshold\)/)
    await userEvent.clear(input)
    await userEvent.type(input, '1')
    await userEvent.click(screen.getByRole('button', { name: 'Recalculate' }))
    expect(await screen.findByText('There is a 30% chance that the total loss is more than 1 unit.')).toBeInTheDocument()
    expect(screen.getByText(/Bond A can lose up to 10 units/)).toBeInTheDocument()
  })
})

describe('worked example page: second checks, each on its own', () => {
  const bounded = (key: string, lower: number, upper: number, unit: string | null = null) =>
    targetResult(key, { status: 'bounded', value: null, lower, upper, unit, omitted_mass_used: 0.01 })

  it('sends zero as zero, not as "no line"', async () => {
    const fetchMock = mockApi()
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    const input = screen.getByLabelText(/The line \(threshold\)/)
    await userEvent.clear(input)
    await userEvent.type(input, '0')
    await userEvent.click(screen.getByRole('button', { name: 'Recalculate' }))
    await waitFor(() => expect(evaluateBodies(fetchMock)).toHaveLength(1))
    expect(evaluateBodies(fetchMock)[0]!.threshold).toBe(0)
    expect(typeof evaluateBodies(fetchMock)[0]!.threshold).toBe('number')
  })

  it('shows both ends of a range for a probability', async () => {
    mockApi({ '/api/v1/engine/evaluate': () => jsonResponse(engineResponse([bounded('exceedance', 0.0123, 0.5)])) })
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    await userEvent.click(screen.getByRole('button', { name: 'Hide the rarest outcome' }))
    await waitFor(() => expect(answer('exceedance')).toHaveTextContent('1.23% to 50%'))
    expect(answer('exceedance')).not.toHaveTextContent('0.01')
  })

  it('does not call a missing answer final', async () => {
    const missing = { status: 'not_computed', value: null, lower: null, upper: null, omitted_mass_used: null, reason: 'x' } as const
    mockApi({
      '/api/v1/engine/evaluate': () =>
        jsonResponse(
          engineResponse(
            [
              targetResult('expected_loss', { value: 2 }),
              targetResult('joint_attachment', { value: 0.01 }),
              targetResult('exceedance', missing),
              targetResult('stop_loss', missing),
              targetResult('both_exhausted', { value: 0.01 }),
            ],
            null,
          ),
        ),
    })
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    await userEvent.click(screen.getByRole('button', { name: 'Remove the line' }))
    await waitFor(() => expect(answers().getAllByText('Not calculated')).toHaveLength(2))
    expect(answers().getAllByText('Final answer')).toHaveLength(3)
    expect(screen.getByRole('article', { name: 'R3: Portfolio exceedance probability' })).not.toHaveTextContent('Final answer')
  })

  it('shows the original answers at once when you go back, with no waiting', async () => {
    mockApi()
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    await userEvent.click(screen.getByRole('button', { name: 'Hide the rarest outcome' }))
    await userEvent.click(screen.getByRole('button', { name: 'Back to the original' }))
    expect(screen.queryByText('Calculating…')).not.toBeInTheDocument()
    expect(answer('joint_attachment')).toHaveTextContent('50%')
  })

  it('lets you go back to the original after an error', async () => {
    mockApi({
      '/api/v1/engine/evaluate': () => jsonResponse({ error: { code: 'invalid_engine_input', message: 'nope' } }, 422),
    })
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    await userEvent.click(screen.getByRole('button', { name: 'Hide the rarest outcome' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('nope')
    await userEvent.click(screen.getByRole('button', { name: 'Back to the original' }))
    expect(await screen.findByTestId('answer-expected_loss')).toHaveTextContent('3.5 units')
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('shows the size of the unknown part in the table', async () => {
    mockApi({ '/api/v1/engine/evaluate': () => jsonResponse(engineResponse([bounded('exceedance', 0, 0.01)])) })
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    await userEvent.click(screen.getByRole('button', { name: 'Hide the rarest outcome' }))
    const table = await screen.findByRole('table', { name: /Every outcome that is listed/ })
    const row = within(table).getByText(/Not listed/).closest('tr')!
    expect(row).toHaveTextContent('1%')
    expect(within(table).getAllByRole('row')).toHaveLength(5)
  })

  it('shows the fingerprints of the newest answer', async () => {
    const newest = { ...engineResponse([targetResult('expected_loss', { value: 9 })]), input_hash: 'c'.repeat(64), seal: 'd'.repeat(64) }
    mockApi({ '/api/v1/engine/evaluate': () => jsonResponse(newest) })
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    await userEvent.click(screen.getByRole('button', { name: 'Remove the line' }))
    await waitFor(() => expect(screen.getByText(/Inputs: c+/)).toBeInTheDocument())
    expect(screen.getByText(/Answer: d+/)).toBeInTheDocument()
    expect(screen.queryByText(/Inputs: a+/)).not.toBeInTheDocument()
  })

  it('still says the answers are decision support after a change', async () => {
    mockApi()
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    await userEvent.click(screen.getByRole('button', { name: 'Remove the line' }))
    await waitFor(() => expect(screen.getByText('4. About these numbers')).toBeInTheDocument())
    expect(screen.getByText(/Decision support only. Not a guaranteed payout./)).toBeInTheDocument()
  })

  it('warns that answers may only be ranges when chances are unknown', async () => {
    mockApi()
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    await userEvent.click(screen.getByRole('button', { name: 'Hide the rarest outcome' }))
    expect(await screen.findByText(/so some answers can only be a range/)).toBeInTheDocument()
  })
})

describe('worked example page: when something goes wrong', () => {
  it('shows an error if the example cannot be loaded, and can try again', async () => {
    let fail = true
    mockApi({
      '/api/v1/engine/example': () => {
        if (fail) throw new TypeError('Failed to fetch')
        return jsonResponse({ description: 'x', request: EXAMPLE_REQUEST, response: engineResponse([]) })
      },
    })
    renderApp('/example')
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Could not load the example')
    expect(alert).toHaveTextContent('Is the backend running?')
    fail = false
    await userEvent.click(screen.getByRole('button', { name: 'Retry' }))
    expect(await screen.findByText(/Two bonds, A and B/)).toBeInTheDocument()
  })

  it("shows the engine's message when it refuses a request, and keeps the page usable", async () => {
    const fetchMock = mockApi({
      '/api/v1/engine/evaluate': () =>
        jsonResponse({ error: { code: 'invalid_engine_input', message: 'threshold: must not be negative', request_id: 'r7' } }, 422),
    })
    renderApp('/example')
    await screen.findByTestId('answer-expected_loss')
    await userEvent.click(screen.getByRole('button', { name: 'Remove the line' }))
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Could not calculate')
    expect(alert).toHaveTextContent('threshold: must not be negative')
    expect(alert).toHaveTextContent('Request ID r7')
    expect(screen.queryByTestId('answer-expected_loss')).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Retry' }))
    await waitFor(() => expect(evaluateBodies(fetchMock)).toHaveLength(2))
  })

  it('is reachable from the sidebar', async () => {
    mockApi()
    renderApp('/')
    const link = within(screen.getByRole('navigation', { name: 'Main navigation' })).getByRole('link', { name: 'How it works' })
    await userEvent.click(link)
    expect(await screen.findByRole('heading', { level: 1, name: 'How it works' })).toBeInTheDocument()
  })
})
