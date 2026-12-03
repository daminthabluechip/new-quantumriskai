import { getDemoReference, getDemoRuns } from '../api/endpoints'
import { RunComparison } from '../components/demo/RunComparison'
import { QUESTIONS } from '../components/example/TargetAnswerCard'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { ErrorState, SkeletonRows } from '../components/ui/States'
import { useApiResource } from '../hooks/useApiResource'
import { formatQuantity } from '../lib/format'

export function ResultsComparisonPage() {
  const reference = useApiResource(getDemoReference)
  const runs = useApiResource(getDemoRuns)

  return (
    <>
      <PageHeader
        title="Results"
        description="The exact answers for the example, and how your runs compare."
      />

      <section aria-label="Exact answers" className="mb-6">
        <h2 className="mb-3 text-sm font-semibold text-slate-900">The exact answers</h2>
        {reference.status === 'loading' && (
          <Card>
            <SkeletonRows rows={4} />
          </Card>
        )}
        {reference.status === 'error' && <ErrorState error={reference.error} onRetry={reference.reload} title="Could not load the exact answers" />}
        {reference.status === 'success' && (
          <>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
              {reference.data.targets.map((t) => (
                <article key={t.key} className="flex flex-col rounded-xl border border-slate-200 bg-white p-4 shadow-sm" aria-label={`${t.code} exact answer`}>
                  <p className="text-xs font-semibold text-accent-700">{t.code}</p>
                  <h3 className="mt-0.5 text-sm font-semibold text-slate-900">{QUESTIONS[t.key] ?? t.name}</h3>
                  <p className="mt-3 text-2xl font-semibold text-slate-900" data-testid={`reference-${t.key}`}>
                    {t.status === 'evaluated' && t.lower !== null ? formatQuantity(t.quantity, t.lower) : '—'}
                  </p>
                </article>
              ))}
            </div>
            <p className="mt-3 max-w-3xl text-sm text-slate-600">
              These answers are exact for this example only.
            </p>
          </>
        )}
      </section>

      {runs.status === 'loading' && (
        <Card>
          <SkeletonRows rows={3} />
        </Card>
      )}
      {runs.status === 'error' && <ErrorState error={runs.error} onRetry={runs.reload} title="Could not load your runs" />}
      {runs.status === 'success' && <RunComparison rows={runs.data} />}
    </>
  )
}
