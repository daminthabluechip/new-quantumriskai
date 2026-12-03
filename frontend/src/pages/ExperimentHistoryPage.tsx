import { useState } from 'react'
import { Link } from 'react-router'
import { getDemoRuns } from '../api/endpoints'
import { RunDetailLoader } from '../components/demo/RunDetailView'
import { HistoryIcon } from '../components/icons'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { EmptyState, ErrorState, SkeletonRows } from '../components/ui/States'
import { StatusBadge } from '../components/ui/StatusBadge'
import { useApiResource } from '../hooks/useApiResource'
import { formatCount, formatDateTime, formatSeconds } from '../lib/format'

export function ExperimentHistoryPage() {
  const runs = useApiResource(getDemoRuns)
  const [selected, setSelected] = useState<string | null>(null)

  return (
    <>
      <PageHeader
        title="Past runs"
        description="Every run you make is saved here."
        actions={
          <Button onClick={runs.reload} disabled={runs.status === 'loading'}>
            Refresh
          </Button>
        }
      />

      <div className="space-y-6">
        <Card title="Saved runs" subtitle="Newest first">
          {runs.status === 'loading' && <SkeletonRows rows={4} />}
          {runs.status === 'error' && <ErrorState error={runs.error} onRetry={runs.reload} />}
          {runs.status === 'success' && runs.data.length === 0 && (
            <EmptyState
              icon={<HistoryIcon />}
              title="No runs yet"
              description="Make a run and it will appear here."
              action={
                <Link to="/simulation" className="rounded-lg bg-accent-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-accent-700">
                  Run a test
                </Link>
              }
            />
          )}
          {runs.status === 'success' && runs.data.length > 0 && (
            <div className="-mx-5 overflow-x-auto">
              <table className="w-full min-w-[560px] text-left text-sm">
                <caption className="sr-only">Saved runs</caption>
                <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th scope="col" className="px-5 py-2 font-medium">Method</th>
                    <th scope="col" className="px-5 py-2 font-medium">Size</th>
                    <th scope="col" className="px-5 py-2 font-medium">Time</th>
                    <th scope="col" className="px-5 py-2 font-medium">When</th>
                    <th scope="col" className="px-5 py-2 font-medium"><span className="sr-only">Open</span></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {runs.data.map((r) =>
                    r.verified ? (
                      <tr key={r.run_id} className={selected === r.run_id ? 'bg-accent-50' : ''}>
                        <td className="px-5 py-2.5 font-medium text-slate-900">{r.method_label}</td>
                        <td className="px-5 py-2.5 text-slate-700">
                          {formatCount(r.samples_per_replicate ?? 0)} × {r.replicates}
                        </td>
                        <td className="px-5 py-2.5 text-slate-700">{formatSeconds(r.wall_seconds ?? 0)}</td>
                        <td className="px-5 py-2.5 text-slate-500">{r.created_utc ? formatDateTime(r.created_utc) : '—'}</td>
                        <td className="px-5 py-2.5 text-right">
                          <Button onClick={() => setSelected(r.run_id)} aria-label={`Open ${r.method_label} run ${r.run_id}`}>
                            Open
                          </Button>
                        </td>
                      </tr>
                    ) : (
                      <tr key={r.run_id} className="bg-red-50">
                        <td className="px-5 py-2.5 font-mono text-xs text-red-900" colSpan={3}>{r.run_id}</td>
                        <td className="px-5 py-2.5">
                          <StatusBadge tone="critical">Failed its check</StatusBadge>
                        </td>
                        <td className="px-5 py-2.5" />
                      </tr>
                    ),
                  )}
                </tbody>
              </table>
              <p className="px-5 pt-3 text-xs text-slate-500">Size is simulations × repeats.</p>
            </div>
          )}
        </Card>

        {selected && <RunDetailLoader runId={selected} />}
      </div>
    </>
  )
}
