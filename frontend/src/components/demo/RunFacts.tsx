import type { DemoRun } from '../../api/types'
import { formatCount, formatDateTime, formatMegabytes, formatSeconds } from '../../lib/format'
import { StatusBadge } from '../ui/StatusBadge'

/** What was run and how long it took. The technical details sit behind one click (open in a report). */
export function RunFacts({ run, open = false }: { run: DemoRun; open?: boolean }) {
  const technical: [string, React.ReactNode][] = [
    ['Seed', run.seed],
    ['The line (threshold)', `${run.threshold} units (1 unit = ${run.unit})`],
    ['Model look-ups', formatCount(run.cost.probability_queries)],
    ['Of which for training', formatCount(run.cost.training_queries)],
    ['Memory used', formatMegabytes(run.cost.peak_memory_bytes)],
    ['Run on', formatDateTime(run.created_utc)],
    ['Software version', run.engine_version],
    ['Where the inputs come from', run.data_sources.join('; ')],
  ]
  return (
    <div className="space-y-3 text-sm">
      <dl className="grid gap-x-6 gap-y-2 sm:grid-cols-[auto_1fr]">
        <dt className="text-slate-500">Method</dt>
        <dd className="font-medium text-slate-900">{run.method_label}</dd>
        <dt className="text-slate-500">Size</dt>
        <dd className="font-medium text-slate-900">
          {formatCount(run.samples_per_replicate)} simulations × {run.replicates} repeats
        </dd>
        <dt className="text-slate-500">Time taken</dt>
        <dd className="font-medium text-slate-900">{formatSeconds(run.cost.wall_seconds)}</dd>
      </dl>
      <details open={open}>
        <summary className="cursor-pointer text-xs font-medium text-slate-600">Technical details</summary>
        <dl className="mt-2 grid gap-x-6 gap-y-2 text-xs sm:grid-cols-[auto_1fr]">
          {technical.map(([name, value]) => (
            <div key={name} className="contents">
              <dt className="text-slate-500">{name}</dt>
              <dd className="font-medium text-slate-900">{value}</dd>
            </div>
          ))}
          <dt className="text-slate-500">Saved record</dt>
          <dd>
            {run.verified ? <StatusBadge tone="good">Checked and intact</StatusBadge> : <StatusBadge tone="critical">Failed its check</StatusBadge>}
          </dd>
          <dt className="text-slate-500">Run id</dt>
          <dd className="break-all font-mono text-slate-700">{run.run_id}</dd>
          <dt className="text-slate-500">Fingerprints</dt>
          <dd className="break-all font-mono text-slate-600">
            <span className="block">Record: {run.manifest_sha256}</span>
            <span className="block">Exact answers record: {run.reference_manifest_sha256}</span>
            <span className="block">Code version: {run.commit ?? 'unknown'}</span>
            {run.uncommitted_changes && (
              <span className="mt-1 block font-sans text-amber-800">The code had unsaved changes when this ran.</span>
            )}
          </dd>
        </dl>
      </details>
    </div>
  )
}
