import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { DemoRunRequest } from '../api/types'
import { buildCsv } from '../lib/reportCsv'
import { DEMO_MODEL, demoRow, demoRun, jsonResponse, mockApi, renderApp } from './utils'

const RUN = demoRun()
const ID = RUN.run_id
const SECOND = demoRun({ run_id: '20261202T102000Z-dddddddddddd', method_key: 'importance', method_label: 'Importance sampling', seed: 5 })
const ROWS = [demoRow({ run_id: SECOND.run_id, method_key: 'importance', method_label: 'Importance sampling', seed: 5 }), demoRow()]

function postedRuns(fetchMock: ReturnType<typeof mockApi>): DemoRunRequest[] {
  const calls = fetchMock.mock.calls as unknown as [RequestInfo | URL, RequestInit | undefined][]
  return calls
    .filter(([url, init]) => String(url).endsWith('/demo/runs') && init?.method === 'POST')
    .map(([, init]) => JSON.parse(String(init?.body)) as DemoRunRequest)
}

// ---------------------------------------------------------------- Simulation Center

describe('Simulation Center', () => {
  it('offers the five methods from the API, saying which are classical', async () => {
    mockApi()
    renderApp('/simulation')
    for (const m of DEMO_MODEL.methods) {
      expect(await screen.findByRole('radio', { name: new RegExp(m.label.replace(/[()]/g, '\\$&')) })).toBeInTheDocument()
    }
    expect(screen.getAllByText('Classical')).toHaveLength(4)
    expect(screen.getByText('Experimental')).toBeInTheDocument()
    expect(screen.queryByRole('note')).not.toBeInTheDocument()
  })
  it('starts with the API defaults and only offers the budgets it lists', async () => {
    mockApi()
    renderApp('/simulation')
    const size = (await screen.findByLabelText('Simulations per repeat')) as HTMLSelectElement
    expect(Array.from(size.options).map((o) => o.textContent)).toEqual(['4,096', '16,384', '65,536'])
    expect(screen.getByLabelText(/^Repeats/)).toHaveValue(10)
    expect(screen.getByLabelText(/^Starting number/)).toHaveValue(2026)
    expect(screen.getByRole('radio', { name: /Plain Monte Carlo/ })).toBeChecked()
  })

  it('sends exactly what was chosen and shows what the engine returned', async () => {
    const fetchMock = mockApi({ '/api/v1/demo/runs': (init) => (init?.method === 'POST' ? jsonResponse(RUN) : jsonResponse([])) })
    renderApp('/simulation')
    await userEvent.click(await screen.findByRole('radio', { name: /Importance sampling/ }))
    await userEvent.selectOptions(screen.getByLabelText('Simulations per repeat'), '16384')
    fireEvent.change(screen.getByLabelText(/^Repeats/), { target: { value: '5' } })
    fireEvent.change(screen.getByLabelText(/^Starting number/), { target: { value: '7' } })
    await userEvent.click(screen.getByRole('button', { name: 'Run' }))
    await screen.findByText('Saved')
    expect(postedRuns(fetchMock)).toEqual([{ method: 'importance', samples: 16384, replicates: 5, seed: 7 }])
  })

  it('shows the exact answer, estimate, range and error exactly as the engine gave them', async () => {
    mockApi()
    renderApp('/simulation')
    await userEvent.click(await screen.findByRole('button', { name: 'Run' }))
    await screen.findByText('Saved')
    // Odd values on purpose: the page must show the API's numbers, not its own.
    const expected: Record<string, [string, string, string, string]> = {
      expected_loss: ['1.5 units', '1.75 units', '1.25 units to 2.25 units', '0.5 units'],
      joint_attachment: ['25%', '30%', '20% to 40%', '10%'],
      exceedance: ['1.25%', '2%', '1.5% to 3%', '0.5%'],
      stop_loss: ['0.5 units', '0.75 units', '0.25 units to 1.25 units', '0.4 units'],
      both_exhausted: ['0.1%', '0.2%', '—', '0.15%'],
    }
    for (const [key, [exact, estimate, interval, rmse]] of Object.entries(expected)) {
      expect(screen.getByTestId(`exact-${key}`)).toHaveTextContent(exact)
      expect(screen.getByTestId(`estimate-${key}`)).toHaveTextContent(estimate)
      expect(screen.getByTestId(`interval-${key}`)).toHaveTextContent(interval)
      expect(screen.getByTestId(`rmse-${key}`)).toHaveTextContent(rmse)
    }
  })
  it('keeps the table to five plain columns and a short reading guide', async () => {
    mockApi()
    renderApp('/simulation')
    await userEvent.click(await screen.findByRole('button', { name: 'Run' }))
    await screen.findByText('Saved')
    const headers = within(screen.getByRole('table', { name: /Each question/ })).getAllByRole('columnheader')
    expect(headers.map((h) => h.textContent)).toEqual(['Question', 'Exact answer', 'This run found', 'Likely range', 'Typical error'])
    expect(screen.getByText(/It is wrong about 1 time in 20/)).toBeInTheDocument()
    expect(screen.queryByText('Average miss')).not.toBeInTheDocument()
    expect(screen.queryByText('Outside the range')).not.toBeInTheDocument()
  })
  it('shows what was run and how long it took, with the technical details folded away', async () => {
    mockApi()
    renderApp('/simulation')
    await userEvent.click(await screen.findByRole('button', { name: 'Run' }))
    await screen.findByText('Saved')
    const facts = screen.getByText('About this run').closest('section')!
    expect(facts).toHaveTextContent('4,096 simulations × 10 repeats')
    expect(facts).toHaveTextContent('2.5 s')
    expect(within(facts).getByText('Technical details').closest('details')).not.toHaveAttribute('open')
    expect(facts).toHaveTextContent('5,000')
    expect(facts).toHaveTextContent('1,234')
    expect(facts).toHaveTextContent('120 MB')
    expect(facts).toHaveTextContent('Checked and intact')
    expect(facts).toHaveTextContent(ID)
  })
  it('links on to the history, the comparison and the report', async () => {
    mockApi()
    renderApp('/simulation')
    await userEvent.click(await screen.findByRole('button', { name: 'Run' }))
    await screen.findByText('Saved')
    const result = within(screen.getByRole('region', { name: 'Result' }))
    expect(result.getByRole('link', { name: 'Past runs' })).toHaveAttribute('href', '/experiments')
    expect(result.getByRole('link', { name: 'Results' })).toHaveAttribute('href', '/results')
    expect(result.getByRole('link', { name: 'Make a report' })).toHaveAttribute('href', `/reports?run=${ID}`)
  })

  it('cannot be started with a size or seed the engine would refuse', async () => {
    mockApi()
    renderApp('/simulation')
    const button = await screen.findByRole('button', { name: 'Run' })
    for (const [field, bad] of [[/^Repeats/, '1'], [/^Repeats/, '21'], [/^Repeats/, '2.5'], [/^Repeats/, ''], [/^Starting number/, '-1'], [/^Starting number/, '1.5'], [/^Starting number/, '']] as const) {
      const input = screen.getByLabelText(field)
      const before = (input as HTMLInputElement).value
      fireEvent.change(input, { target: { value: bad } })
      expect(button).toBeDisabled()
      fireEvent.change(input, { target: { value: before } })
      expect(button).toBeEnabled()
    }
  })

  it('shows that it is running and cannot be started twice', async () => {
    let release: (value: Response) => void = () => undefined
    const fetchMock = mockApi({
      '/api/v1/demo/runs': (init) =>
        init?.method === 'POST' ? new Promise<Response>((resolve) => { release = resolve }) : jsonResponse([]),
    })
    renderApp('/simulation')
    await userEvent.click(await screen.findByRole('button', { name: 'Run' }))
    expect(await screen.findByText(/Running… this can take up to a minute/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Running…' })).toBeDisabled()
    fireEvent.submit(screen.getByRole('form', { name: 'New run' }))
    expect(postedRuns(fetchMock)).toHaveLength(1)
    release(jsonResponse(RUN))
    expect(await screen.findByText('Saved')).toBeInTheDocument()
    expect(screen.queryByText(/Running… this can take up to a minute/)).not.toBeInTheDocument()
  })

  it("shows the engine's message when a run cannot be made, and stays usable", async () => {
    mockApi({
      '/api/v1/demo/runs': () => jsonResponse({ error: { code: 'invalid_demo_run', message: 'the run failed: budget too small', request_id: 'r9' } }, 422),
    })
    renderApp('/simulation')
    await userEvent.click(await screen.findByRole('radio', { name: /Tensor train/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Run' }))
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('The run did not finish')
    expect(alert).toHaveTextContent('the run failed: budget too small')
    expect(alert).toHaveTextContent('Request ID r9')
    expect(screen.getByRole('button', { name: 'Run' })).toBeEnabled()
    expect(screen.queryByText('Saved')).not.toBeInTheDocument()
  })

  it('shows an error if the model cannot be loaded', async () => {
    mockApi({ '/api/v1/demo/model': () => { throw new TypeError('Failed to fetch') } })
    renderApp('/simulation')
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not load the example')
    expect(screen.queryByRole('button', { name: 'Run' })).not.toBeInTheDocument()
  })
})

describe('Simulation Center: second checks', () => {
  it.each(['monte_carlo', 'scrambled_sobol', 'stratified', 'importance', 'tensor_train'] as const)('sends %s when that method is chosen', async (key) => {
    const fetchMock = mockApi()
    renderApp('/simulation')
    const label = DEMO_MODEL.methods.find((m) => m.key === key)!.label.replace(/[()]/g, '\\$&')
    await userEvent.click(await screen.findByRole('radio', { name: new RegExp(label) }))
    await userEvent.click(screen.getByRole('button', { name: 'Run' }))
    await screen.findByText('Saved')
    expect(postedRuns(fetchMock)[0]?.method).toBe(key)
  })

  it('does not send a run when the form is submitted with a size the engine would refuse', async () => {
    const fetchMock = mockApi()
    renderApp('/simulation')
    fireEvent.change(await screen.findByLabelText(/^Repeats/), { target: { value: '99' } })
    fireEvent.submit(screen.getByRole('form', { name: 'New run' }))
    fireEvent.change(screen.getByLabelText(/^Repeats/), { target: { value: '10' } })
    fireEvent.change(screen.getByLabelText(/^Starting number/), { target: { value: 'abc' } })
    fireEvent.submit(screen.getByRole('form', { name: 'New run' }))
    expect(postedRuns(fetchMock)).toHaveLength(0)
    expect(screen.queryByText(/Running… this can take up to a minute/)).not.toBeInTheDocument()
  })
})

// ---------------------------------------------------------------- Experiment History

describe('Experiment History', () => {
  it('lists the saved runs with their size and time, and no technical columns', async () => {
    mockApi({ '/api/v1/demo/runs': () => jsonResponse(ROWS) })
    renderApp('/experiments')
    const table = await screen.findByRole('table', { name: 'Saved runs' })
    const rows = within(table).getAllByRole('row').slice(1)
    expect(rows).toHaveLength(2)
    expect(rows[0]).toHaveTextContent('Importance sampling')
    expect(rows[0]).toHaveTextContent('4,096 × 10')
    expect(rows[1]).toHaveTextContent('Plain Monte Carlo')
    expect(rows[1]).toHaveTextContent('2.5 s')
    expect(within(table).queryByText('Seed')).not.toBeInTheDocument()
    expect(within(table).queryByText('Intact')).not.toBeInTheDocument()
  })
  it('says so when nothing has been run yet, and points to Run a test', async () => {
    mockApi({ '/api/v1/demo/runs': () => jsonResponse([]) })
    renderApp('/experiments')
    expect(await screen.findByText('No runs yet')).toBeInTheDocument()
    expect(within(screen.getByRole('main')).getByRole('link', { name: 'Run a test' })).toHaveAttribute('href', '/simulation')
  })
  it('opens one run and shows its numbers against the exact answers', async () => {
    mockApi({ '/api/v1/demo/runs': () => jsonResponse([demoRow()]), [`/api/v1/demo/runs/${ID}`]: () => jsonResponse(RUN) })
    renderApp('/experiments')
    await userEvent.click(await screen.findByRole('button', { name: `Open Plain Monte Carlo run ${ID}` }))
    expect(await screen.findByTestId('estimate-expected_loss')).toHaveTextContent('1.75 units')
    expect(screen.getByTestId('exact-expected_loss')).toHaveTextContent('1.5 units')
    expect(screen.getByText('Checked and intact')).toBeInTheDocument()
  })

  it('lists a record that fails its check as failed and never shows its numbers', async () => {
    const bad = '20261201T000000Z-eeeeeeeeeeee'
    mockApi({
      '/api/v1/demo/runs': () => jsonResponse([demoRow(), { ...demoRow(), run_id: bad, verified: false, method_key: null, method_label: null }]),
    })
    renderApp('/experiments')
    const table = await screen.findByRole('table', { name: 'Saved runs' })
    const row = within(table).getByText(bad).closest('tr')!
    expect(within(row).getByText('Failed its check')).toBeInTheDocument()
    expect(within(row).queryByRole('button')).not.toBeInTheDocument()
  })

  it('explains that an altered record cannot be shown when its detail is refused', async () => {
    mockApi({
      '/api/v1/demo/runs': () => jsonResponse([demoRow()]),
      [`/api/v1/demo/runs/${ID}`]: () => jsonResponse({ error: { code: 'record_failed_verification', message: 'This run record no longer matches its fingerprints.' } }, 409),
    })
    renderApp('/experiments')
    await userEvent.click(await screen.findByRole('button', { name: /^Open Plain Monte Carlo run/ }))
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('This run cannot be shown')
    expect(screen.getByText('Failed its check')).toBeInTheDocument()
    expect(screen.queryByTestId('estimate-expected_loss')).not.toBeInTheDocument()
  })

  it('marks only the failed record as failed, and offers to open only the good one', async () => {
    const bad = '20261201T000000Z-eeeeeeeeeeee'
    mockApi({
      '/api/v1/demo/runs': () => jsonResponse([demoRow(), { ...demoRow(), run_id: bad, verified: false, method_key: null, method_label: null }]),
    })
    renderApp('/experiments')
    await screen.findByRole('table', { name: 'Saved runs' })
    expect(screen.getAllByText('Failed its check')).toHaveLength(1)
    expect(screen.getAllByRole('button', { name: /^Open Plain Monte Carlo run/ })).toHaveLength(1)
  })
  it('can be refreshed', async () => {
    const fetchMock = mockApi({ '/api/v1/demo/runs': () => jsonResponse([demoRow()]) })
    renderApp('/experiments')
    await screen.findByRole('table', { name: 'Saved runs' })
    const count = () => fetchMock.mock.calls.filter(([url]) => String(url).endsWith('/demo/runs')).length
    const before = count()
    await userEvent.click(screen.getByRole('button', { name: 'Refresh' }))
    await waitFor(() => expect(count()).toBe(before + 1))
  })

  it('shows an error if the list cannot be loaded', async () => {
    mockApi({ '/api/v1/demo/runs': () => { throw new TypeError('Failed to fetch') } })
    renderApp('/experiments')
    expect(await screen.findByRole('alert')).toHaveTextContent('Is the backend running?')
  })
})

// ---------------------------------------------------------------- Results & Comparison

describe('Results & Comparison', () => {
  it('shows the exact answers from the engine', async () => {
    mockApi()
    renderApp('/results')
    expect(await screen.findByTestId('reference-expected_loss')).toHaveTextContent('1.5 units')
    expect(screen.getByTestId('reference-joint_attachment')).toHaveTextContent('25%')
    expect(screen.getByTestId('reference-exceedance')).toHaveTextContent('1.25%')
    expect(screen.getByTestId('reference-stop_loss')).toHaveTextContent('0.5 units')
    expect(screen.getByTestId('reference-both_exhausted')).toHaveTextContent('0.1%')
    expect(screen.getByText(/exact for this example only/)).toBeInTheDocument()
    expect(screen.queryByText('Exact')).not.toBeInTheDocument()
  })
  it('compares the ticked runs against the exact answers without ranking them', async () => {
    mockApi({
      '/api/v1/demo/runs': () => jsonResponse(ROWS),
      [`/api/v1/demo/runs/${ID}`]: () => jsonResponse(RUN),
      [`/api/v1/demo/runs/${SECOND.run_id}`]: () => jsonResponse({ ...SECOND, targets: SECOND.targets.map((t) => ({ ...t, estimate: 0.5, rmse: 0.125 })) }),
    })
    renderApp('/results')
    await userEvent.click(await screen.findByRole('checkbox', { name: /Plain Monte Carlo/ }))
    await userEvent.click(screen.getByRole('checkbox', { name: /Importance sampling/ }))
    expect(await screen.findByTestId(`compare-${ID}-expected_loss`)).toHaveTextContent('1.75 units')
    expect(screen.getByTestId(`compare-${ID}-expected_loss`)).toHaveTextContent('typical error 0.5 units')
    expect(screen.getByTestId(`compare-${SECOND.run_id}-joint_attachment`)).toHaveTextContent('50%')
    expect(screen.getByTestId(`compare-${SECOND.run_id}-joint_attachment`)).toHaveTextContent('typical error 12.5%')
    expect(screen.getByTestId('compare-exact-expected_loss')).toHaveTextContent('1.5 units')
    const page = document.body.textContent ?? ''
    expect(page).toMatch(/does not rank the methods/)
    expect(page).not.toMatch(/\b(winner|best method|ranking:)/i)
  })

  it('allows at most four runs at once', async () => {
    const rows = Array.from({ length: 5 }, (_, i) => demoRow({ run_id: `2026120210000${i}Z-ffffffffffff`, seed: i }))
    mockApi({ '/api/v1/demo/runs': () => jsonResponse(rows) })
    renderApp('/results')
    const boxes = await screen.findAllByRole('checkbox')
    for (const box of boxes.slice(0, 4)) await userEvent.click(box)
    expect(boxes[4]).toBeDisabled()
    await userEvent.click(boxes[0]!)
    expect(boxes[4]).toBeEnabled()
  })

  it('never asks for more than four runs, even if the fifth box is pressed', async () => {
    const rows = Array.from({ length: 5 }, (_, i) => demoRow({ run_id: `2026120210000${i}Z-ffffffffffff`, seed: i }))
    const routes: Record<string, () => Response> = { '/api/v1/demo/runs': () => jsonResponse(rows) }
    for (const row of rows) routes[`/api/v1/demo/runs/${row.run_id}`] = () => jsonResponse(demoRun({ run_id: row.run_id, seed: row.seed ?? 0 }))
    const fetchMock = mockApi(routes)
    renderApp('/results')
    const boxes = await screen.findAllByRole('checkbox')
    for (const box of boxes) await userEvent.click(box)
    await screen.findByTestId(`compare-${rows[0]!.run_id}-expected_loss`)
    const details = (fetchMock.mock.calls as unknown as [RequestInfo | URL][]).filter(([u]) => /\/demo\/runs\/\d/.test(String(u)))
    expect(new Set(details.map(([u]) => String(u))).size).toBe(4)
    expect(boxes.filter((b) => (b as HTMLInputElement).checked)).toHaveLength(4)
  })

  it('says what to do when there are no runs, and skips unverified ones', async () => {
    mockApi({ '/api/v1/demo/runs': () => jsonResponse([{ ...demoRow(), verified: false }]) })
    renderApp('/results')
    expect(await screen.findByText(/You have no runs yet/)).toBeInTheDocument()
    expect(screen.queryByRole('checkbox')).not.toBeInTheDocument()
  })

  it('shows an error if the exact answers cannot be loaded', async () => {
    mockApi({ '/api/v1/demo/reference': () => { throw new TypeError('Failed to fetch') } })
    renderApp('/results')
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not load the exact answers')
  })

  it('shows an error if a chosen run cannot be loaded', async () => {
    mockApi({
      '/api/v1/demo/runs': () => jsonResponse([demoRow()]),
      [`/api/v1/demo/runs/${ID}`]: () => jsonResponse({ error: { code: 'record_failed_verification', message: 'altered' } }, 409),
    })
    renderApp('/results')
    await userEvent.click(await screen.findByRole('checkbox'))
    expect(await screen.findByText('Could not load the chosen runs')).toBeInTheDocument()
  })
})

// ---------------------------------------------------------------- Reports

describe('Reports', () => {
  afterEach(() => {
    delete (URL as unknown as Record<string, unknown>).createObjectURL
    delete (URL as unknown as Record<string, unknown>).revokeObjectURL
  })

  it('says what to do when there are no runs', async () => {
    mockApi({ '/api/v1/demo/runs': () => jsonResponse([]) })
    renderApp('/reports')
    expect(await screen.findByText('No runs to report on')).toBeInTheDocument()
  })

  it('makes a report for the chosen run with the labels it needs and the details open', async () => {
    mockApi({ '/api/v1/demo/runs': () => jsonResponse([demoRow()]), [`/api/v1/demo/runs/${ID}`]: () => jsonResponse(RUN) })
    renderApp('/reports')
    await userEvent.selectOptions(await screen.findByLabelText('Run'), ID)
    const report = await screen.findByRole('article', { name: 'Report' })
    expect(report).toHaveTextContent('Sample data')
    expect(report).toHaveTextContent('Decision support only. Not a guaranteed payout.')
    expect(report).toHaveTextContent('Synthetic multi-unit model; not the ADB model.')
    expect(report).toHaveTextContent('Model status: candidate')
    expect(report).toHaveTextContent('synthetic 12-unit three-regime mixture')
    expect(report).toHaveTextContent('c'.repeat(64))
    expect(report).toHaveTextContent('It has not been reviewed or approved.')
    expect(within(report).getByText('Technical details').closest('details')).toHaveAttribute('open')
    expect(within(report).getByTestId('estimate-expected_loss')).toHaveTextContent('1.75 units')
    expect(within(report).getByTestId('interval-expected_loss')).toHaveTextContent('1.25 units to 2.25 units')
  })
  it('lists the runs to choose from by method, size and time, not by seed', async () => {
    mockApi({ '/api/v1/demo/runs': () => jsonResponse([demoRow()]) })
    renderApp('/reports')
    const select = (await screen.findByLabelText('Run')) as HTMLSelectElement
    const option = Array.from(select.options).find((o) => o.value === ID)!
    expect(option.textContent).toMatch(/^Plain Monte Carlo · 4,096 × 10 · /)
    expect(option.textContent).not.toMatch(/seed/i)
  })
  it('opens the run named in the address', async () => {
    mockApi({ '/api/v1/demo/runs': () => jsonResponse([demoRow()]), [`/api/v1/demo/runs/${ID}`]: () => jsonResponse(RUN) })
    renderApp(`/reports?run=${ID}`)
    expect(await screen.findByRole('article', { name: 'Report' })).toBeInTheDocument()
    expect(screen.getByLabelText('Run')).toHaveValue(ID)
  })

  it('prints through the browser', async () => {
    const print = vi.fn()
    vi.stubGlobal('print', print)
    mockApi({ '/api/v1/demo/runs': () => jsonResponse([demoRow()]), [`/api/v1/demo/runs/${ID}`]: () => jsonResponse(RUN) })
    renderApp(`/reports?run=${ID}`)
    await userEvent.click(await screen.findByRole('button', { name: 'Print or save as PDF' }))
    expect(print).toHaveBeenCalledTimes(1)
  })

  it('downloads the same numbers as CSV', async () => {
    let captured: Blob | undefined
    Object.defineProperty(URL, 'createObjectURL', { configurable: true, value: (blob: Blob) => { captured = blob; return 'blob:test' } })
    Object.defineProperty(URL, 'revokeObjectURL', { configurable: true, value: () => undefined })
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined)
    mockApi({ '/api/v1/demo/runs': () => jsonResponse([demoRow()]), [`/api/v1/demo/runs/${ID}`]: () => jsonResponse(RUN) })
    renderApp(`/reports?run=${ID}`)
    await userEvent.click(await screen.findByRole('button', { name: 'Download CSV' }))
    expect(click).toHaveBeenCalledTimes(1)
    const text = await new Promise<string>((resolve) => {
      const reader = new FileReader()
      reader.onload = () => resolve(String(reader.result))
      reader.readAsText(captured!)
    })
    expect(text).toBe(buildCsv(RUN))
    click.mockRestore()
  })

  it('shows an error if the report cannot be made', async () => {
    mockApi({
      '/api/v1/demo/runs': () => jsonResponse([demoRow()]),
      [`/api/v1/demo/runs/${ID}`]: () => jsonResponse({ error: { code: 'record_failed_verification', message: 'altered' } }, 409),
    })
    renderApp(`/reports?run=${ID}`)
    expect(await screen.findByRole('alert')).toHaveTextContent('This report cannot be made')
    expect(screen.queryByRole('article', { name: 'Report' })).not.toBeInTheDocument()
  })
})

describe('report CSV', () => {
  const lines = buildCsv(RUN).trimEnd().split('\n')

  it('starts with the labels so they travel with the numbers', () => {
    expect(lines[0]).toContain('synthetic data; not the ADB model')
    expect(lines).toContain('Use,Decision support only. Not a guaranteed payout.')
    expect(lines).toContain(`Run,${ID}`)
    expect(lines).toContain('Seed,2026')
    expect(lines).toContain(`Record fingerprint (SHA-256),${'c'.repeat(64)}`)
  })

  it('has one row of unchanged API numbers for each of the five targets', () => {
    const head = lines.findIndex((l) => l.startsWith('code,target'))
    expect(lines.slice(head + 1)).toHaveLength(5)
    expect(lines[head + 1]).toBe('R1,Expected principal loss,1.5,1.75,1.25,2.25,0.95,0.25,0.5,contains_all_of_reference_range')
    expect(lines[head + 5]).toBe('R5,Both bonds exhausted,0.001,0.002,,,,0.001,0.0015,no_interval')
  })

  it('keeps the exact value and the estimate in separate columns', () => {
    const head = lines.findIndex((l) => l.startsWith('code,target'))
    const columns = lines[head]!.split(',')
    const first = lines[head + 1]!.split(',')
    expect(first[columns.indexOf('exact_value')]).toBe('1.5')
    expect(first[columns.indexOf('estimate')]).toBe('1.75')
    expect(first[columns.indexOf('interval_lower')]).toBe('1.25')
    expect(first[columns.indexOf('bias')]).toBe('0.25')
  })

  it('quotes text that contains commas, quotes or line breaks', () => {
    const csv = buildCsv(demoRun({ assumptions: ['a, b', 'say "hi"'], data_sources: ['x\ny'] }))
    expect(csv).toContain('"a, b | say ""hi"""')
    expect(csv).toContain('"x\ny"')
  })
})

// ---------------------------------------------------------------- Data and Scenarios

describe('Data and Scenarios', () => {
  it('shows the sample data, with the conditions as percentages and no upload button', async () => {
    mockApi()
    renderApp('/data')
    const card = await screen.findByTestId('demo-dataset')
    expect(card).toHaveTextContent('Sample data')
    expect(card).toHaveTextContent('A (up to 15 units), B (up to 15 units)')
    expect(card).toHaveTextContent('12, each losing 0, 2, 5 units')
    expect(card).toHaveTextContent('95%')
    expect(card).toHaveTextContent('3.5%')
    expect(card).toHaveTextContent('1.5%')
    expect(screen.queryByRole('button', { name: /Upload/ })).not.toBeInTheDocument()
    expect(within(screen.getByRole('main')).getByRole('link', { name: 'Try your own' })).toHaveAttribute('href', '/try')
    expect(document.body.textContent).not.toMatch(/Specification|§/)
  })
  it('shows the three conditions of the example, and one line about the official scenarios', async () => {
    mockApi()
    renderApp('/scenarios')
    const list = await screen.findByRole('list', { name: 'The conditions of the example' })
    expect(within(list).getAllByRole('listitem')).toHaveLength(3)
    expect(screen.getByText(/The official benchmark scenarios are not included yet/)).toBeInTheDocument()
    expect(screen.queryByText('Definition pending')).not.toBeInTheDocument()
    expect(document.body.textContent).not.toMatch(/Specification|§|G0\d|USD/)
  })
})
