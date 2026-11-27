import { getCatalog } from '../api/endpoints'
import { IllustrativeLineChart } from '../components/charts/IllustrativeLineChart'
import { ChartIcon } from '../components/icons'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { EmptyState, ErrorState, SkeletonRows } from '../components/ui/States'
import { StatusBadge } from '../components/ui/StatusBadge'
import { useApiResource } from '../hooks/useApiResource'
import { ILLUSTRATIVE_EXCEEDANCE_CURVE } from '../mocks/illustrative'

const exceedancePreview = ILLUSTRATIVE_EXCEEDANCE_CURVE.map(({ t, p }) => ({ x: t, p }))

export function ResultsComparisonPage() {
  const catalog = useApiResource(getCatalog)

  return (
    <>
      <PageHeader
        title="Results & Comparison"
        description="Risk targets with uncertainty, exceedance curves, and scenario and method comparisons. Every estimate will carry its interval, model version, assumptions and data source."
      />

      <section aria-label="Risk targets" className="mb-6">
        {catalog.status === 'loading' && (
          <Card>
            <SkeletonRows rows={5} />
          </Card>
        )}
        {catalog.status === 'error' && <ErrorState error={catalog.error} onRetry={catalog.reload} />}
        {catalog.status === 'success' && (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
            {catalog.data.risk_targets.map((t) => (
              <article key={t.key} className="flex flex-col rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                <p className="text-xs font-semibold text-accent-700">{t.code}</p>
                <h2 className="mt-0.5 text-sm font-semibold text-slate-900">{t.name}</h2>
                <p className="mt-2 rounded bg-slate-50 px-2 py-1 font-mono text-xs text-slate-700">{t.definition}</p>
                <p className="mt-2 flex-1 text-xs text-slate-500">{t.interpretation}</p>
                <div className="mt-3 border-t border-slate-100 pt-3">
                  <p className="text-lg font-semibold text-slate-400" aria-label={`${t.name} value not computed`}>
                    —
                  </p>
                  <StatusBadge tone="neutral">Not computed</StatusBadge>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>

      <div className="grid gap-6 xl:grid-cols-2">
        <Card title="Exceedance curve P(L > t): layout preview" subtitle="Real curves will come from the risk analytics module">
          <IllustrativeLineChart
            data={exceedancePreview}
            series={[{ key: 'p', label: 'Placeholder curve' }]}
            xLabel="Threshold t (arbitrary units)"
            yLabel="Probability (illustrative)"
            step
          />
        </Card>
        <Card title="Method comparison" subtitle="Equal-query and equal-wall-time comparisons (spec §5.4)">
          <EmptyState
            icon={<ChartIcon />}
            title="No completed runs to compare"
            description="Comparisons require completed runs on identical scenario definitions."
          />
        </Card>
      </div>
    </>
  )
}
