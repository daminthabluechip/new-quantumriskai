import { useState } from 'react'
import { HistoryIcon } from '../components/icons'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { MockDataBanner } from '../components/ui/MockDataBanner'
import { PageHeader } from '../components/ui/PageHeader'
import { EmptyState } from '../components/ui/States'
import { StatusBadge } from '../components/ui/StatusBadge'
import { ILLUSTRATIVE_EXPERIMENT_ROWS } from '../mocks/illustrative'

/** Fields required by specification §3 (experiment tracking), §5.4 and §9. */
const RECORD_FIELDS = [
  'Seeds and replicate streams',
  'Algorithm and parameters',
  'Code and dependency versions',
  'Resource budget (queries or wall time)',
  'Runtime and peak memory',
  'Training and inference probability-model evaluations, separately',
  'Accuracy against exact reference where one exists',
  'Immutable configuration and result manifest',
]

export function ExperimentHistoryPage() {
  const [showPreview, setShowPreview] = useState(false)

  return (
    <>
      <PageHeader
        title="Experiment History"
        description="Every run is recorded with an immutable configuration and a reproducible result manifest."
        actions={
          <Button variant="secondary" onClick={() => setShowPreview((v) => !v)} aria-pressed={showPreview}>
            {showPreview ? 'Hide layout preview' : 'Show layout preview'}
          </Button>
        }
      />

      <div className="grid gap-6 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <Card title="Experiments">
            {showPreview ? (
              <>
                <MockDataBanner>
                  Demonstration data only: placeholder rows showing the table layout. No experiments have been run.
                </MockDataBanner>
                <div className="-mx-5 overflow-x-auto">
                  <table className="w-full min-w-[560px] text-left text-sm">
                    <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
                      <tr>
                        <th className="px-5 py-2 font-medium">Run ID</th>
                        <th className="px-5 py-2 font-medium">Scenario</th>
                        <th className="px-5 py-2 font-medium">Method</th>
                        <th className="px-5 py-2 font-medium">Status</th>
                        <th className="px-5 py-2 font-medium">Created</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {ILLUSTRATIVE_EXPERIMENT_ROWS.map((r) => (
                        <tr key={r.id}>
                          <td className="px-5 py-2.5 font-mono text-xs">{r.id}</td>
                          <td className="px-5 py-2.5 text-slate-500">{r.scenario}</td>
                          <td className="px-5 py-2.5 text-slate-500">{r.method}</td>
                          <td className="px-5 py-2.5">
                            <StatusBadge tone="mock">{r.status}</StatusBadge>
                          </td>
                          <td className="px-5 py-2.5 text-slate-500">{r.created}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            ) : (
              <EmptyState
                icon={<HistoryIcon />}
                title="No experiments recorded"
                description="Experiment tracking (module M8) is not implemented yet."
              />
            )}
          </Card>
        </div>
        <Card title="What each record will contain" subtitle="Specification §3, §5.4, §6, §9">
          <ul className="space-y-2 text-sm text-slate-700">
            {RECORD_FIELDS.map((f) => (
              <li key={f} className="flex gap-2">
                <span className="mt-1.5 size-1.5 shrink-0 rounded-full bg-accent-600" aria-hidden="true" />
                {f}
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </>
  )
}
