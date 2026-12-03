import { useCallback } from 'react'
import { Link } from 'react-router'
import { getDemoRun } from '../../api/endpoints'
import type { DemoRun } from '../../api/types'
import { useApiResource } from '../../hooks/useApiResource'
import { Card } from '../ui/Card'
import { ErrorState, SkeletonRows } from '../ui/States'
import { StatusBadge } from '../ui/StatusBadge'
import { RunFacts } from './RunFacts'
import { HowToRead, RunResultsTable } from './RunResultsTable'

export function RunDetailView({ run }: { run: DemoRun }) {
  return (
    <div className="space-y-6">
      <Card
        title={run.method_label}
        subtitle="Compared with the exact answers"
        actions={
          <Link
            to={`/reports?run=${encodeURIComponent(run.run_id)}`}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Make a report
          </Link>
        }
      >
        <RunResultsTable run={run} />
        <div className="mt-4">
          <HowToRead />
        </div>
      </Card>
      <Card title="About this run">
        <RunFacts run={run} />
      </Card>
    </div>
  )
}

/** Loads one saved run. If its record no longer matches its fingerprints, no numbers are shown. */
export function RunDetailLoader({ runId }: { runId: string }) {
  const fetcher = useCallback((signal: AbortSignal) => getDemoRun(runId, signal), [runId])
  const run = useApiResource(fetcher)
  if (run.status === 'loading') {
    return (
      <Card>
        <SkeletonRows rows={5} />
      </Card>
    )
  }
  if (run.status === 'error') {
    const failed = run.error.code === 'record_failed_verification'
    return (
      <div className="space-y-3">
        {failed && <StatusBadge tone="critical">Failed its check</StatusBadge>}
        <ErrorState error={run.error} onRetry={run.reload} title={failed ? 'This run cannot be shown' : 'Could not load this run'} />
      </div>
    )
  }
  return <RunDetailView run={run.data} />
}
