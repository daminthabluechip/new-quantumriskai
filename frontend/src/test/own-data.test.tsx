import { fireEvent, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { EngineRequest } from '../api/types'
import { chanceTotal, checkInputs, EXAMPLE_INPUTS, toRequest, type OwnInputs } from '../lib/ownData'
import { engineResponse, jsonResponse, mockApi, renderApp, targetResult } from './utils'

const READY: OwnInputs = { ...EXAMPLE_INPUTS, confirmed: true }
const row = (id: number, lossA: string, lossB: string, chance: string) => ({ id, lossA, lossB, chance })

function sent(fetchMock: ReturnType<typeof mockApi>): EngineRequest[] {
  const calls = fetchMock.mock.calls as unknown as [RequestInfo | URL, RequestInit | undefined][]
  return calls
    .filter(([url, init]) => String(url).endsWith('/engine/evaluate') && init?.method === 'POST')
    .map(([, init]) => JSON.parse(String(init?.body)) as EngineRequest)
}

const type = (label: string | RegExp, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } })
const confirm = () => userEvent.click(screen.getByRole('checkbox', { name: /sample numbers/ }))
const calculate = () => userEvent.click(screen.getByRole('button', { name: 'Calculate' }))

describe('turning typed numbers into a request', () => {
  it('turns percentages into probabilities and keeps the amounts as typed', () => {
    const request = toRequest({ ...READY, nameA: ' North ', principalA: '50', threshold: '', unknown: '5', rows: [row(1, '0', '0', '95')] })
    expect(request.bonds).toEqual([{ name: 'North', principal: 50 }, { name: 'B', principal: 10 }])
    expect(request.cells).toEqual([{ first_loss: 0, second_loss: 0, probability: 0.95 }])
    expect(request.omitted_mass).toBe(0.05)
    expect(request.threshold).toBeNull()
    expect(request.synthetic).toBe(true)
  })

  it('accepts the example once the box is ticked, and not before', () => {
    expect(checkInputs(READY)).toEqual([])
    expect(checkInputs(EXAMPLE_INPUTS)).toEqual(['Tick the box to confirm these are sample numbers.'])
  })

  it.each([
    [{ nameB: 'A' }, 'The two bonds need different names.'],
    [{ nameA: ' ' }, 'Give both bonds a name.'],
    [{ principalA: '0' }, 'Each bond amount must be a whole number above 0.'],
    [{ principalB: '2.5' }, 'Each bond amount must be a whole number above 0.'],
    [{ years: '0' }, 'Years must be a number above 0, up to 100.'],
    [{ threshold: '-1' }, 'The line must be a whole number, or left empty.'],
    [{ rows: [] }, 'Add at least one outcome.'],
    [{ rows: [row(1, '11', '0', '100')] }, 'Outcome 1: bond A cannot lose more than its amount (10).'],
    [{ rows: [row(1, '0', '1.5', '100')] }, 'Outcome 1: the loss of bond B must be a whole number.'],
    [{ rows: [row(1, '0', '0', '101')] }, 'Outcome 1: the chance must be a number from 0 to 100.'],
    [{ rows: [row(1, '0', '0', '50'), row(2, '00', '0', '50')] }, 'Outcome 2: the same losses are listed twice.'],
    [{ unknown: 'abc' }, 'The unknown chance must be a number from 0 to 100.'],
    [{ rows: [row(1, '0', '0', '90')] }, 'The chances, with the unknown part, must add up to 100%. They add up to 90%.'],
  ])('refuses %j in plain words', (change, message) => {
    expect(checkInputs({ ...READY, ...change })).toContain(message)
  })

  it('allows decimals that add up to 100 and counts the unknown part', () => {
    const rows = [row(1, '0', '0', '33.3'), row(2, '1', '0', '33.3'), row(3, '0', '1', '23.4')]
    expect(chanceTotal({ ...READY, rows, unknown: '10' })).toBeCloseTo(100, 9)
    expect(checkInputs({ ...READY, rows, unknown: '10' })).toEqual([])
  })
})

describe('Try your own page', () => {
  it('is in the menu and starts with the example filled in', async () => {
    mockApi()
    renderApp('/')
    await userEvent.click(within(screen.getByRole('navigation', { name: 'Main navigation' })).getByRole('link', { name: 'Try your own' }))
    expect(await screen.findByRole('heading', { level: 1, name: 'Try your own' })).toBeInTheDocument()
    expect(screen.getByLabelText(/Amount of first bond/)).toHaveValue('10')
    expect(screen.getByLabelText('Outcome 1: chance')).toHaveValue('81')
    expect(screen.getByTestId('chance-total')).toHaveTextContent('100%')
  })

  it('sends exactly what was typed to the engine', async () => {
    const fetchMock = mockApi()
    renderApp('/try')
    type(/Name of first bond/, 'North')
    type(/Amount of first bond/, '20')
    type(/The line/, '15')
    type('Outcome 4: first bond loss', '20')
    await confirm()
    await calculate()
    await screen.findByTestId('answer-expected_loss')
    expect(sent(fetchMock)).toHaveLength(1)
    const body = sent(fetchMock)[0]!
    expect(body.bonds[0]).toEqual({ name: 'North', principal: 20 })
    expect(body.threshold).toBe(15)
    expect(body.cells[3]).toEqual({ first_loss: 20, second_loss: 10, probability: 0.01 })
  })

  it('shows the answers the engine returned, not its own', async () => {
    mockApi({ '/api/v1/engine/evaluate': () => jsonResponse(engineResponse([targetResult('expected_loss', { value: 7.5, unit: '1 XTS' })])) })
    renderApp('/try')
    await confirm()
    await calculate()
    expect(await screen.findByTestId('answer-expected_loss')).toHaveTextContent('7.5 units')
  })

  it('says what to fix and sends nothing when something is wrong', async () => {
    const fetchMock = mockApi()
    renderApp('/try')
    type('Outcome 1: chance', '50')
    await calculate()
    const alert = screen.getByRole('alert', { name: 'Please fix' })
    expect(alert).toHaveTextContent('must add up to 100%. They add up to 69%.')
    expect(alert).toHaveTextContent('Tick the box')
    expect(sent(fetchMock)).toHaveLength(0)
  })

  it('removes old answers as soon as a number changes', async () => {
    mockApi()
    renderApp('/try')
    await confirm()
    await calculate()
    await screen.findByTestId('answer-expected_loss')
    type(/Amount of first bond/, '30')
    expect(screen.queryByTestId('answer-expected_loss')).not.toBeInTheDocument()
  })

  it('can add and remove outcomes, and go back to the example', async () => {
    const fetchMock = mockApi()
    renderApp('/try')
    await userEvent.click(screen.getByRole('button', { name: 'Remove outcome 4' }))
    await userEvent.click(screen.getByRole('button', { name: 'Add outcome' }))
    type('Outcome 4: first bond loss', '5')
    type('Outcome 4: second bond loss', '5')
    type('Outcome 4: chance', '1')
    await confirm()
    await calculate()
    await screen.findByTestId('answer-expected_loss')
    expect(sent(fetchMock)[0]!.cells[3]).toEqual({ first_loss: 5, second_loss: 5, probability: 0.01 })
    await userEvent.click(screen.getByRole('button', { name: 'Fill with the example' }))
    expect(screen.getByLabelText('Outcome 4: first bond loss')).toHaveValue('10')
    expect(screen.getByRole('checkbox', { name: /sample numbers/ })).not.toBeChecked()
  })

  it("shows the engine's message if it refuses the numbers", async () => {
    mockApi({
      '/api/v1/engine/evaluate': () => jsonResponse({ error: { code: 'invalid_engine_input', message: 'unit: not allowed' } }, 422),
    })
    renderApp('/try')
    await confirm()
    await calculate()
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Could not calculate')
    expect(alert).toHaveTextContent('unit: not allowed')
  })
})
