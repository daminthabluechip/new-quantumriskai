/**
 * Turns what a person typed into a request for the engine, and says in plain words what is wrong with it.
 * It only checks and rewrites inputs (a percentage becomes a probability). It calculates no risk value.
 */
import type { EngineRequest } from '../api/types'

export interface OutcomeRow {
  id: number
  lossA: string
  lossB: string
  chance: string // percent
}

export interface OwnInputs {
  nameA: string
  principalA: string
  nameB: string
  principalB: string
  years: string
  threshold: string // empty means "no line"
  unknown: string // percent of chance that is not listed
  rows: OutcomeRow[]
  confirmed: boolean
}

export const MAX_ROWS = 100
const WHOLE = /^\d{1,12}$/
const DECIMAL = /^\d+(\.\d+)?$/
const TOLERANCE = 1e-9

export const EXAMPLE_INPUTS: OwnInputs = {
  nameA: 'A',
  principalA: '10',
  nameB: 'B',
  principalB: '10',
  years: '1',
  threshold: '10',
  unknown: '0',
  rows: [
    { id: 1, lossA: '0', lossB: '0', chance: '81' },
    { id: 2, lossA: '0', lossB: '10', chance: '9' },
    { id: 3, lossA: '10', lossB: '0', chance: '9' },
    { id: 4, lossA: '10', lossB: '10', chance: '1' },
  ],
  confirmed: false,
}

const percent = (text: string): number | null => {
  const value = text.trim()
  return DECIMAL.test(value) && Number(value) <= 100 ? Number(value) : null
}

/** The chances typed so far, added up (including the unknown part). Null while any box cannot be read. */
export function chanceTotal(inputs: OwnInputs): number | null {
  const values = [...inputs.rows.map((r) => percent(r.chance)), percent(inputs.unknown || '0')]
  return values.some((v) => v === null) ? null : (values as number[]).reduce((sum, v) => sum + v, 0)
}

/** Everything that must be fixed before the engine is asked. An empty list means ready. */
export function checkInputs(inputs: OwnInputs): string[] {
  const problems: string[] = []
  const nameA = inputs.nameA.trim()
  const nameB = inputs.nameB.trim()
  if (!nameA || !nameB) problems.push('Give both bonds a name.')
  else if (nameA === nameB) problems.push('The two bonds need different names.')

  const principals = [inputs.principalA.trim(), inputs.principalB.trim()]
  const principalsOk = principals.map((p) => WHOLE.test(p) && Number(p) > 0)
  if (principalsOk.includes(false)) problems.push('Each bond amount must be a whole number above 0.')

  const years = inputs.years.trim()
  if (!DECIMAL.test(years) || Number(years) <= 0 || Number(years) > 100) problems.push('Years must be a number above 0, up to 100.')
  if (inputs.threshold.trim() !== '' && !WHOLE.test(inputs.threshold.trim())) {
    problems.push('The line must be a whole number, or left empty.')
  }

  if (inputs.rows.length === 0) problems.push('Add at least one outcome.')
  const seen = new Set<string>()
  inputs.rows.forEach((row, index) => {
    const at = `Outcome ${index + 1}`
    const losses = [row.lossA.trim(), row.lossB.trim()]
    losses.forEach((loss, bond) => {
      const name = (bond === 0 ? nameA : nameB) || (bond === 0 ? 'A' : 'B')
      if (!WHOLE.test(loss)) problems.push(`${at}: the loss of bond ${name} must be a whole number.`)
      else if (principalsOk[bond] && Number(loss) > Number(principals[bond])) {
        problems.push(`${at}: bond ${name} cannot lose more than its amount (${principals[bond]}).`)
      }
    })
    if (percent(row.chance) === null) problems.push(`${at}: the chance must be a number from 0 to 100.`)
    if (losses.every((l) => WHOLE.test(l))) {
      const key = losses.map(Number).join(',')
      if (seen.has(key)) problems.push(`${at}: the same losses are listed twice.`)
      seen.add(key)
    }
  })

  if (percent(inputs.unknown || '0') === null) problems.push('The unknown chance must be a number from 0 to 100.')
  const total = chanceTotal(inputs)
  if (total !== null && inputs.rows.length > 0 && Math.abs(total - 100) > TOLERANCE) {
    problems.push(`The chances, with the unknown part, must add up to 100%. They add up to ${Number(total.toFixed(6))}%.`)
  }
  if (!inputs.confirmed) problems.push('Tick the box to confirm these are sample numbers.')
  return problems
}

/** Only call this when ``checkInputs`` returned nothing. */
export function toRequest(inputs: OwnInputs): EngineRequest {
  return {
    unit: { currency: 'XTS', value: '1' },
    term_years: Number(inputs.years),
    bonds: [
      { name: inputs.nameA.trim(), principal: Number(inputs.principalA) },
      { name: inputs.nameB.trim(), principal: Number(inputs.principalB) },
    ],
    threshold: inputs.threshold.trim() === '' ? null : Number(inputs.threshold),
    cells: inputs.rows.map((r) => ({
      first_loss: Number(r.lossA),
      second_loss: Number(r.lossB),
      probability: Number(r.chance) / 100,
    })),
    omitted_mass: Number(inputs.unknown || '0') / 100,
    source: 'numbers typed into the Try your own page',
    synthetic: true,
  }
}
