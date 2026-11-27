import { getCatalog } from '../api/endpoints'
import { CpuIcon } from '../components/icons'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { EmptyState } from '../components/ui/States'
import { StatusBadge } from '../components/ui/StatusBadge'
import { useApiResource } from '../hooks/useApiResource'

/** Methods named in specification §3 (classical) and §5.2 (quantum-inspired). */
const CLASSICAL_METHODS = [
  'Exact small-state enumeration',
  'Monte Carlo',
  'Scrambled Sobol',
  'Stratified sampling',
  'Importance sampling',
]
const QUANTUM_INSPIRED_METHODS = ['Tensor-network representation (MPS / tensor train) with proposal sampling']

function MethodList({ title, subtitle, methods }: { title: string; subtitle: string; methods: string[] }) {
  return (
    <Card title={title} subtitle={subtitle}>
      <ul className="divide-y divide-slate-100">
        {methods.map((m) => (
          <li key={m} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm">
            <span className="text-slate-800">{m}</span>
            <StatusBadge tone="neutral">Not implemented</StatusBadge>
          </li>
        ))}
      </ul>
    </Card>
  )
}

const fieldClass =
  'mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm disabled:bg-slate-50 disabled:text-slate-400'

export function SimulationCenterPage() {
  const catalog = useApiResource(getCatalog)
  const scenarios = catalog.status === 'success' ? catalog.data.scenarios : []

  return (
    <>
      <PageHeader
        title="Simulation Center"
        description="Configure and submit estimation runs. Classical baselines and the quantum-inspired research engine are separate modules compared through one harness."
      />

      <div className="mb-6 grid gap-6 lg:grid-cols-2">
        <MethodList title="Classical benchmark engine" subtitle="Module M4 · specification §3" methods={CLASSICAL_METHODS} />
        <MethodList
          title="Quantum-inspired research engine"
          subtitle="Module M5 · specification §5.2 · no advantage is assumed"
          methods={QUANTUM_INSPIRED_METHODS}
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <Card title="New run" subtitle="Disabled until the estimation engines exist">
            <form onSubmit={(e) => e.preventDefault()} aria-describedby="run-disabled-note">
              <fieldset disabled className="grid gap-4 sm:grid-cols-2">
                <label className="text-sm font-medium text-slate-700">
                  Scenario
                  <select className={fieldClass} defaultValue="">
                    <option value="">Select a scenario</option>
                    {scenarios.map((s) => (
                      <option key={s.key} value={s.key}>
                        {s.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="text-sm font-medium text-slate-700">
                  Method
                  <select className={fieldClass} defaultValue="">
                    <option value="">Select a method</option>
                    {[...CLASSICAL_METHODS, ...QUANTUM_INSPIRED_METHODS].map((m) => (
                      <option key={m}>{m}</option>
                    ))}
                  </select>
                </label>
                <label className="text-sm font-medium text-slate-700">
                  Budget type
                  <select className={fieldClass} defaultValue="queries">
                    <option value="queries">Equal probability-model evaluations</option>
                    <option value="walltime">Equal wall time</option>
                  </select>
                </label>
                <label className="text-sm font-medium text-slate-700">
                  Budget
                  <input className={fieldClass} type="number" placeholder="Not yet defined (G14)" />
                </label>
                <label className="text-sm font-medium text-slate-700">
                  Replicates
                  <input className={fieldClass} type="number" placeholder="Not yet defined (G14)" />
                </label>
                <label className="text-sm font-medium text-slate-700">
                  Root seed
                  <input className={fieldClass} type="number" placeholder="e.g. 12345" />
                </label>
              </fieldset>
              <p id="run-disabled-note" className="mt-4 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600">
                Runs are disabled so that the interface cannot produce unvalidated numbers. They will be enabled once the
                engines pass their tests.
              </p>
              <div className="mt-4 flex justify-end">
                <Button type="submit" variant="primary" disabled>
                  Submit run
                </Button>
              </div>
            </form>
          </Card>
        </div>
        <Card title="Run queue">
          <EmptyState icon={<CpuIcon />} title="No runs queued" description="Submitted runs and their status will appear here." />
        </Card>
      </div>
    </>
  )
}
