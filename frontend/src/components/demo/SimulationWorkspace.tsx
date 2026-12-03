import { useRef, useState } from 'react'
import { Link } from 'react-router'
import { ApiError } from '../../api/client'
import { startDemoRun } from '../../api/endpoints'
import type { DemoMethodKey, DemoModel, DemoRun } from '../../api/types'
import { formatCount } from '../../lib/format'
import { Button } from '../ui/Button'
import { Card } from '../ui/Card'
import { ErrorState, LoadingState } from '../ui/States'
import { StatusBadge } from '../ui/StatusBadge'
import { RunDetailView } from './RunDetailView'

type State =
  | { status: 'idle' }
  | { status: 'running' }
  | { status: 'done'; run: DemoRun }
  | { status: 'error'; error: ApiError }

const fieldClass = 'mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm'

/** Choose a method and a size, press Run: the real engine runs it and records it. */
export function SimulationWorkspace({ model }: { model: DemoModel }) {
  const [method, setMethod] = useState<DemoMethodKey>('monte_carlo')
  const [samples, setSamples] = useState(model.budgets[0] ?? 4096)
  const [replicates, setReplicates] = useState(String(model.replicates_default))
  const [seed, setSeed] = useState(String(model.default_seed))
  const [state, setState] = useState<State>({ status: 'idle' })
  const controller = useRef<AbortController | null>(null)

  const repeats = Number(replicates)
  const seedNumber = Number(seed)
  const valid =
    Number.isInteger(repeats) && repeats >= model.replicates_min && repeats <= model.replicates_max &&
    /^\d+$/.test(seed.trim()) && Number.isSafeInteger(seedNumber)
  const running = state.status === 'running'

  async function run(event: React.FormEvent) {
    event.preventDefault()
    if (!valid || running) return
    controller.current?.abort()
    const next = new AbortController()
    controller.current = next
    setState({ status: 'running' })
    try {
      const result = await startDemoRun({ method, samples, replicates: repeats, seed: seedNumber }, next.signal)
      if (!next.signal.aborted) setState({ status: 'done', run: result })
    } catch (cause) {
      if (next.signal.aborted) return
      setState({ status: 'error', error: cause instanceof ApiError ? cause : new ApiError(String(cause), 'network') })
    }
  }

  return (
    <div className="space-y-6">
      <Card title="1. Choose a method" subtitle="Each one estimates the same five answers.">
        <form onSubmit={run} aria-label="New run">
          <fieldset disabled={running} className="space-y-4">
            <legend className="sr-only">Method</legend>
            <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
              {model.methods.map((m) => (
                <label
                  key={m.key}
                  className={`flex cursor-pointer flex-col gap-1 rounded-lg border p-3 text-sm ${
                    method === m.key ? 'border-accent-600 bg-accent-50' : 'border-slate-200 bg-white hover:bg-slate-50'
                  }`}
                >
                  <span className="flex items-center gap-2">
                    <input type="radio" name="method" value={m.key} checked={method === m.key} onChange={() => setMethod(m.key)} />
                    <span className="font-medium text-slate-900">{m.label}</span>
                  </span>
                  <span>
                    <StatusBadge tone={m.kind === 'classical' ? 'neutral' : 'info'}>
                      {m.kind === 'classical' ? 'Classical' : 'Experimental'}
                    </StatusBadge>
                  </span>
                  <span className="text-slate-600">{m.plain}</span>
                </label>
              ))}
            </div>

            <div className="grid gap-4 sm:grid-cols-3">
              <label className="text-sm font-medium text-slate-700">
                Simulations per repeat
                <select className={fieldClass} value={samples} onChange={(e) => setSamples(Number(e.target.value))}>
                  {model.budgets.map((b) => (
                    <option key={b} value={b}>
                      {formatCount(b)}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-sm font-medium text-slate-700">
                Repeats ({model.replicates_min} to {model.replicates_max})
                <input className={fieldClass} type="number" min={model.replicates_min} max={model.replicates_max} step={1}
                  value={replicates} onChange={(e) => setReplicates(e.target.value)} />
              </label>
              <label className="text-sm font-medium text-slate-700">
                Starting number (any whole number)
                <input className={fieldClass} type="number" min={0} step={1} value={seed} onChange={(e) => setSeed(e.target.value)} />
              </label>
            </div>
            <p className="text-xs text-slate-500">
              The same choices and starting number always give the same answers. Bigger runs take longer, up to about a minute.
            </p>
            <div className="flex justify-end">
              <Button type="submit" variant="primary" disabled={!valid || running}>
                {running ? 'Running…' : 'Run'}
              </Button>
            </div>
          </fieldset>
        </form>
      </Card>

      <section aria-label="Result" aria-live="polite">
        {state.status === 'running' && <LoadingState label="Running… this can take up to a minute." />}
        {state.status === 'error' && <ErrorState error={state.error} title="The run did not finish" />}
        {state.status === 'done' && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-3 text-sm">
              <StatusBadge tone="good">Saved</StatusBadge>
              <span className="text-slate-600">Find it in</span>
              <Link to="/experiments" className="font-medium text-accent-700 underline">Past runs</Link>
              <span className="text-slate-600">or compare it in</span>
              <Link to="/results" className="font-medium text-accent-700 underline">Results</Link>.
            </div>
            <RunDetailView run={state.run} />
          </div>
        )}
      </section>
    </div>
  )
}
