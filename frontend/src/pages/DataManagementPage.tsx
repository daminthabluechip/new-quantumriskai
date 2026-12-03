import { Link } from 'react-router'
import { getDemoModel } from '../api/endpoints'
import { DatabaseIcon } from '../components/icons'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { EmptyState, ErrorState, SkeletonRows } from '../components/ui/States'
import { StatusBadge } from '../components/ui/StatusBadge'
import { useApiResource } from '../hooks/useApiResource'
import { formatPercent } from '../lib/format'

export function DataManagementPage() {
  const model = useApiResource(getDemoModel)
  return (
    <>
      <PageHeader title="Data" description="The information the example is built from." />

      <div className="grid gap-6">
        <Card title="Sample data">
          {model.status === 'loading' && <SkeletonRows rows={4} />}
          {model.status === 'error' && <ErrorState error={model.error} onRetry={model.reload} />}
          {model.status === 'success' && (
            <div className="space-y-4 text-sm text-slate-700" data-testid="demo-dataset">
              <StatusBadge tone="info">Sample data</StatusBadge>
              <p className="max-w-3xl">{model.data.description}</p>
              <dl className="grid gap-x-8 gap-y-2 sm:grid-cols-2 lg:grid-cols-4">
                <div>
                  <dt className="text-xs text-slate-500">Bonds</dt>
                  <dd className="font-medium">{model.data.bonds.map((b) => `${b.name} (up to ${b.principal} units)`).join(', ')}</dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Exposures</dt>
                  <dd className="font-medium">{model.data.exposures}, each losing {model.data.exposure_levels.join(', ')} units</dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Length</dt>
                  <dd className="font-medium">{model.data.term_years} years</dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">The line (threshold)</dt>
                  <dd className="font-medium">{model.data.threshold} units</dd>
                </div>
              </dl>
              <div className="-mx-1 overflow-x-auto">
                <table className="w-full min-w-[28rem] text-left">
                  <caption className="sr-only">The three conditions of the example</caption>
                  <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
                    <tr>
                      <th scope="col" className="px-1 py-2 font-medium">Condition</th>
                      <th scope="col" className="px-1 py-2 font-medium">How often</th>
                      <th scope="col" className="px-1 py-2 font-medium">What it means</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {model.data.regimes.map((r) => (
                      <tr key={r.name}>
                        <td className="px-1 py-2 font-medium text-slate-900">{r.name}</td>
                        <td className="px-1 py-2">{formatPercent(r.weight)}</td>
                        <td className="px-1 py-2 text-slate-600">{r.plain}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </Card>

        <Card title="Your own data">
          <EmptyState
            icon={<DatabaseIcon />}
            title="Type your own numbers"
            description="File upload isn't available. You can type sample numbers and get the answers."
            action={
              <Link to="/try" className="rounded-lg bg-accent-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-accent-700">
                Try your own
              </Link>
            }
          />
        </Card>
      </div>
    </>
  )
}
