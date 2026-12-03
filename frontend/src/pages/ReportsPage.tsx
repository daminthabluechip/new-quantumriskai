import { useCallback, useState } from 'react'
import { useSearchParams } from 'react-router'
import { getDemoRun, getDemoRuns } from '../api/endpoints'
import { RunReport } from '../components/demo/RunReport'
import { ReportIcon } from '../components/icons'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { EmptyState, ErrorState, SkeletonRows } from '../components/ui/States'
import { useApiResource } from '../hooks/useApiResource'
import { formatCount, formatDateTime } from '../lib/format'
import { buildCsv } from '../lib/reportCsv'
import type { DemoRun } from '../api/types'

function downloadCsv(run: DemoRun) {
  const blob = new Blob([buildCsv(run)], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `demo-report-${run.run_id}.csv`
  link.click()
  URL.revokeObjectURL(url)
}

function ReportView({ runId }: { runId: string }) {
  const fetcher = useCallback((signal: AbortSignal) => getDemoRun(runId, signal), [runId])
  const run = useApiResource(fetcher)
  if (run.status === 'loading') {
    return (
      <Card>
        <SkeletonRows rows={6} />
      </Card>
    )
  }
  if (run.status === 'error') {
    return <ErrorState error={run.error} onRetry={run.reload} title="This report cannot be made" />
  }
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap justify-end gap-2 print:hidden">
        <Button onClick={() => downloadCsv(run.data)}>Download CSV</Button>
        <Button variant="primary" onClick={() => window.print()}>
          Print or save as PDF
        </Button>
      </div>
      <RunReport run={run.data} />
    </div>
  )
}

export function ReportsPage() {
  const runs = useApiResource(getDemoRuns)
  const [params, setParams] = useSearchParams()
  const [selected, setSelected] = useState<string>(params.get('run') ?? '')

  function choose(id: string) {
    setSelected(id)
    setParams(id ? { run: id } : {}, { replace: true })
  }

  return (
    <>
      <PageHeader
        title="Reports"
        description="Pick a run to get a report you can print or save as a PDF, or download the numbers as a CSV file."
      />

      <div className="print:hidden">
        <Card title="Choose a run">
          {runs.status === 'loading' && <SkeletonRows rows={2} />}
          {runs.status === 'error' && <ErrorState error={runs.error} onRetry={runs.reload} />}
          {runs.status === 'success' && runs.data.filter((r) => r.verified).length === 0 && (
            <EmptyState icon={<ReportIcon />} title="No runs to report on" description="Make a run in Run a test first." />
          )}
          {runs.status === 'success' && runs.data.some((r) => r.verified) && (
            <label className="block text-sm font-medium text-slate-700">
              Run
              <select
                className="mt-1 block w-full max-w-xl rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                value={selected}
                onChange={(e) => choose(e.target.value)}
              >
                <option value="">Select a run</option>
                {runs.data
                  .filter((r) => r.verified)
                  .map((r) => (
                    <option key={r.run_id} value={r.run_id}>
                      {r.method_label} · {formatCount(r.samples_per_replicate ?? 0)} × {r.replicates}{r.created_utc ? ` · ${formatDateTime(r.created_utc)}` : ''}
                    </option>
                  ))}
              </select>
            </label>
          )}
        </Card>
      </div>

      <div className="mt-6">{selected ? <ReportView runId={selected} /> : null}</div>
    </>
  )
}
