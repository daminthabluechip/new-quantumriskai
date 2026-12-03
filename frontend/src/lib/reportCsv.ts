import type { DemoRun } from '../api/types'

function cell(value: string | number | null): string {
  if (value === null) return ''
  const text = String(value)
  return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text
}

/**
 * The run as CSV. Every number is the engine's, written out unchanged: nothing is calculated here.
 * The labels the specification requires come first so they travel with the numbers.
 */
export function buildCsv(run: DemoRun): string {
  const rows: (string | number | null)[][] = [
    ['QuantumRisk AI demonstration report (synthetic data; not the ADB model)'],
    ['Use', run.use],
    ['Run', run.run_id],
    ['Method', run.method_label],
    ['Simulations per repeat', run.samples_per_replicate],
    ['Repeats', run.replicates],
    ['Seed', run.seed],
    ['Threshold T (units)', run.threshold],
    ['Unit', run.unit],
    ['Engine version', run.engine_version],
    ['Data source', run.data_sources.join('; ')],
    ['Assumptions', run.assumptions.join(' | ')],
    ['Record fingerprint (SHA-256)', run.manifest_sha256],
    ['Exact reference run', run.reference_run_id],
    [],
    ['code', 'target', 'exact_value', 'estimate', 'interval_lower', 'interval_upper', 'confidence_level', 'bias', 'rmse', 'interval_vs_exact'],
    ...run.targets.map((t) => [
      t.code, t.name, t.reference_lower, t.estimate, t.interval?.lower ?? null, t.interval?.upper ?? null,
      t.interval?.confidence_level ?? null, t.bias, t.rmse, t.interval_vs_reference,
    ]),
  ]
  return rows.map((row) => row.map(cell).join(',')).join('\n') + '\n'
}
