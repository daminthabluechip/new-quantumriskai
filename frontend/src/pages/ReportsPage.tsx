import { ReportIcon } from '../components/icons'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { EmptyState } from '../components/ui/States'

/** From specification §8 (workflow) and §13 (controls). */
const REQUIRED_CONTENT = [
  'Model version',
  'Model assumptions',
  'Data source and provenance',
  'Uncertainty for every estimate',
  'Audit references to run manifests',
  'Reviewer approval',
]

export function ReportsPage() {
  return (
    <>
      <PageHeader
        title="Reports"
        description="Technical PDF and CSV reports with model assumptions and audit references, exported after reviewer approval."
        actions={
          <>
            <Button disabled title="No approved results to export">
              Export CSV
            </Button>
            <Button variant="primary" disabled title="No approved results to export">
              Export PDF
            </Button>
          </>
        }
      />

      <div className="grid gap-6 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <Card title="Available reports">
            <EmptyState
              icon={<ReportIcon />}
              title="No reports available"
              description="Reports can be generated once runs have been completed and approved by a reviewer."
            />
          </Card>
        </div>
        <Card title="Every report will include" subtitle="Specification §8 and §13">
          <ul className="space-y-2 text-sm text-slate-700">
            {REQUIRED_CONTENT.map((item) => (
              <li key={item} className="flex gap-2">
                <span className="mt-1.5 size-1.5 shrink-0 rounded-full bg-accent-600" aria-hidden="true" />
                {item}
              </li>
            ))}
          </ul>
          <p className="mt-4 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">
            Stochastic estimates are never presented as guaranteed payouts. Results support analysis and require expert
            review before financial decisions.
          </p>
        </Card>
      </div>
    </>
  )
}
