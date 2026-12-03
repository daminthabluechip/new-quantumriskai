import { describe, expect, it } from 'vitest'
import { formatCount, formatMegabytes, formatPercent, formatQuantity, formatSeconds, formatUnits } from '../lib/format'

describe('formatPercent (display only)', () => {
  it.each([
    [0, '0%'],
    [0.01, '1%'],
    [0.0123, '1.23%'],
    [0.5, '50%'],
    [1, '100%'],
    [0.123456, '12.3%'],
    [0.81, '81%'],
    [0.0000078, '0.00078%'],
    [0.000767842, '0.0768%'],
  ])('writes %s as %s', (probability, text) => {
    expect(formatPercent(probability)).toBe(text)
  })

  it('does not show floating-point noise', () => {
    expect(formatPercent(0.09999999999999999)).toBe('10%')
    expect(formatPercent(1 - 0.9)).toBe('10%')
  })
})

describe('formatUnits (display only)', () => {
  it.each([
    [0, '0 units'],
    [1, '1 unit'],
    [2, '2 units'],
    [2.5, '2.5 units'],
    [1.9999999999999998, '2 units'],
    [0.1, '0.1 units'],
    [12345.678, '12,350 units'],
  ])('writes %s as %s', (amount, text) => {
    expect(formatUnits(amount)).toBe(text)
  })
})

describe('the other display helpers', () => {
  it('writes a value as a percentage or in units by its kind', () => {
    expect(formatQuantity('probability', 0.25)).toBe('25%')
    expect(formatQuantity('money_counts', 0.25)).toBe('0.25 units')
  })

  it('writes counts, times and memory for people', () => {
    expect(formatCount(65536)).toBe('65,536')
    expect(formatSeconds(0.73)).toBe('0.73 s')
    expect(formatSeconds(125.4)).toBe('125 s')
    expect(formatMegabytes(120 * 1_048_576)).toBe('120 MB')
  })
})
