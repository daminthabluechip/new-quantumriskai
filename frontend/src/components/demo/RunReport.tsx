import type { DemoRun } from '../../api/types'
import { formatCount } from '../../lib/format'
import { StatusBadge } from '../ui/StatusBadge'
import { HowToRead, RunResultsTable } from './RunResultsTable'
import { RunFacts } from './RunFacts'

/** A printable report for one saved run. Print it from the browser to get a PDF. */
export function RunReport({ run }: { run: DemoRun }) {
  return (
    <article aria-label="Report" className="space-y-6 rounded-xl border border-slate-200 bg-white p-6 shadow-sm print:border-0 print:p-0 print:shadow-none">
      <header className="border-b border-slate-200 pb-4">
        <StatusBadge tone="info">Sample data</StatusBadge>
        <h2 className="mt-2 text-xl font-semibold text-slate-900">Report: {run.method_label}</h2>
        <p className="mt-1 text-sm text-slate-600">
          {formatCount(run.samples_per_replicate)} simulations × {run.replicates} repeats on an invented example. {run.use}
        </p>
      </header>

      <section aria-labelledby="report-results">
        <h3 id="report-results" className="mb-2 text-sm font-semibold text-slate-900">Results</h3>
        <RunResultsTable run={run} />
        <div className="mt-3">
          <HowToRead />
        </div>
      </section>

      <section aria-labelledby="report-run">
        <h3 id="report-run" className="mb-2 text-sm font-semibold text-slate-900">About this run</h3>
        <RunFacts run={run} open />
      </section>

      <section aria-labelledby="report-assumptions">
        <h3 id="report-assumptions" className="mb-2 text-sm font-semibold text-slate-900">Assumptions and data</h3>
        <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">
          {run.assumptions.map((line) => (
            <li key={line}>{line}</li>
          ))}
          <li>Model status: {run.model_status}. Data source: {run.data_sources.join('; ')}.</li>
        </ul>
      </section>

      <section aria-labelledby="report-limits">
        <h3 id="report-limits" className="mb-2 text-sm font-semibold text-slate-900">Please note</h3>
        <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">
          <li>This is not a forecast and not a guaranteed payout.</li>
          <li>It has not been reviewed or approved.</li>
          <li>The ranges describe random sampling only. They do not show whether the model itself is right.</li>
        </ul>
      </section>
    </article>
  )
}
