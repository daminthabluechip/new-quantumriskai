import { getDemoModel } from '../api/endpoints'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { ErrorState, SkeletonRows } from '../components/ui/States'
import { StatusBadge } from '../components/ui/StatusBadge'
import { useApiResource } from '../hooks/useApiResource'
import { formatPercent } from '../lib/format'

export function ScenarioConfigurationPage() {
  const demo = useApiResource(getDemoModel)

  return (
    <>
      <PageHeader title="Scenarios" description="The situations the example can be in." />

      <div className="grid gap-6">
        <Card title="The example">
          {demo.status === 'loading' && <SkeletonRows rows={3} />}
          {demo.status === 'error' && <ErrorState error={demo.error} onRetry={demo.reload} />}
          {demo.status === 'success' && (
            <>
              <div className="mb-3">
                <StatusBadge tone="info">Sample data</StatusBadge>
              </div>
              <p className="mb-3 max-w-3xl text-sm text-slate-700">{demo.data.description}</p>
              <ul className="grid gap-3 md:grid-cols-3" aria-label="The conditions of the example">
                {demo.data.regimes.map((r) => (
                  <li key={r.name} className="rounded-lg border border-slate-200 p-3 text-sm">
                    <p className="font-medium text-slate-900">{r.name}</p>
                    <p className="text-xs text-slate-500">Happens {formatPercent(r.weight)} of the time</p>
                    <p className="mt-1 text-slate-600">{r.plain}</p>
                  </li>
                ))}
              </ul>
            </>
          )}
        </Card>

        <Card title="Official scenarios">
          <p className="text-sm text-slate-700">
            The official benchmark scenarios are not included yet, because their definitions are not available to this project.
          </p>
        </Card>
      </div>
    </>
  )
}
