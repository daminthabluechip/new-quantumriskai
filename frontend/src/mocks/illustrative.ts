/**
 * ILLUSTRATIVE PLACEHOLDER DATA — NOT REAL RESULTS.
 *
 * These numbers are synthetic shapes used only to preview chart layouts.
 * They are not ADB benchmark values, not outputs of any algorithm, and use
 * arbitrary units. Every component that renders them must show <MockDataBanner/>.
 * Series are deliberately named neutrally ("Series A/B") so no comparison
 * between real methods is implied.
 */

export const IS_MOCK = true as const

export interface IllustrativePoint {
  x: number
  a: number
  b: number
}

/** Generic decreasing curves on log-spaced x (arbitrary units). */
export const ILLUSTRATIVE_BUDGET_SERIES: IllustrativePoint[] = [
  { x: 1_000, a: 0.42, b: 0.55 },
  { x: 2_000, a: 0.3, b: 0.41 },
  { x: 4_000, a: 0.21, b: 0.33 },
  { x: 8_000, a: 0.15, b: 0.24 },
  { x: 16_000, a: 0.11, b: 0.17 },
  { x: 32_000, a: 0.075, b: 0.12 },
  { x: 64_000, a: 0.053, b: 0.085 },
]

/** Generic non-increasing step curve (arbitrary units). */
export const ILLUSTRATIVE_EXCEEDANCE_CURVE: { t: number; p: number }[] = [
  { t: 0, p: 0.3 },
  { t: 10, p: 0.22 },
  { t: 20, p: 0.15 },
  { t: 30, p: 0.11 },
  { t: 40, p: 0.07 },
  { t: 50, p: 0.045 },
  { t: 60, p: 0.03 },
  { t: 70, p: 0.018 },
  { t: 80, p: 0.01 },
]

export interface IllustrativeExperimentRow {
  id: string
  scenario: string
  method: string
  status: string
  created: string
}

export const ILLUSTRATIVE_EXPERIMENT_ROWS: IllustrativeExperimentRow[] = [
  { id: 'MOCK-0003', scenario: 'placeholder', method: 'placeholder', status: 'Preview only', created: '—' },
  { id: 'MOCK-0002', scenario: 'placeholder', method: 'placeholder', status: 'Preview only', created: '—' },
  { id: 'MOCK-0001', scenario: 'placeholder', method: 'placeholder', status: 'Preview only', created: '—' },
]
