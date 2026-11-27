import { DatabaseIcon, LockIcon } from '../components/icons'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { EmptyState } from '../components/ui/States'

/** Verbatim from specification §7 "Data Inputs and Governance". */
const DATA_GROUPS = [
  {
    group: 'Hazard rates',
    fields: 'Peril, geography, occurrence rate, magnitude/severity bins, exceedance probability',
    validation: 'Units, monotonic exceedance curves, temporal consistency',
  },
  {
    group: 'Dependence',
    fields: 'Shared-event rates, conditional trigger probabilities, copula/graph parameters',
    validation: 'Feasibility of rates, symmetry assumptions, stress ranges',
  },
  {
    group: 'Exposure',
    fields: 'Country/zone, asset type, insured value, currency, coverage',
    validation: 'Currency normalization, geographic resolution, missing values',
  },
  {
    group: 'Contracts',
    fields: 'Principal, triggers, payout steps, limits, caps, term, threshold',
    validation: 'Boundary tests, caps, event accumulation',
  },
  {
    group: 'Reference results',
    fields: 'Scenario, metric, exact value, tolerance',
    validation: 'Version-controlled canonical fixtures',
  },
]

export function DataManagementPage() {
  return (
    <>
      <PageHeader
        title="Data Management"
        description="Register and validate hazard, dependence, exposure, contract and reference datasets."
        actions={
          <Button variant="primary" disabled title="Data ingestion (module M1) is not implemented yet">
            Upload dataset
          </Button>
        }
      />

      <div className="grid gap-6">
        <Card title="Registered datasets">
          <EmptyState
            icon={<DatabaseIcon />}
            title="No datasets registered"
            description="Dataset upload, schema validation and provenance tracking (module M1) are not implemented yet."
          />
        </Card>

        <Card title="Required input data groups" subtitle="Specification §7, minimum fields and validation considerations">
          <div className="-mx-5 overflow-x-auto">
            <table className="w-full min-w-[720px] text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-5 py-2 font-medium">Data group</th>
                  <th className="px-5 py-2 font-medium">Minimum fields</th>
                  <th className="px-5 py-2 font-medium">Validation considerations</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {DATA_GROUPS.map((g) => (
                  <tr key={g.group} className="align-top">
                    <td className="px-5 py-3 font-medium text-slate-800">{g.group}</td>
                    <td className="px-5 py-3 text-slate-600">{g.fields}</td>
                    <td className="px-5 py-3 text-slate-600">{g.validation}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card title="Data governance" subtitle="Specification §7">
          <ul className="space-y-2 text-sm text-slate-700">
            <li className="flex gap-2">
              <LockIcon className="mt-0.5 shrink-0 text-slate-400" width={16} height={16} />
              Use synthetic or openly licensed inputs for initial research unless specific datasets are approved.
            </li>
            <li className="flex gap-2">
              <LockIcon className="mt-0.5 shrink-0 text-slate-400" width={16} height={16} />
              ADB rules require a Fair Data Use Agreement for sensitive challenge data.
            </li>
            <li className="flex gap-2">
              <LockIcon className="mt-0.5 shrink-0 text-slate-400" width={16} height={16} />
              Provenance, access restrictions, retention policies and controls against exposing proprietary risk or customer data.
            </li>
          </ul>
        </Card>
      </div>
    </>
  )
}
