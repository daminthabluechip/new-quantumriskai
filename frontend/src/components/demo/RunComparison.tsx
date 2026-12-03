import { useEffect, useState } from 'react'
import { ApiError } from '../../api/client'
import { getDemoRun } from '../../api/endpoints'
import type { DemoRun, DemoRunRow } from '../../api/types'
import { formatCount, formatDateTime, formatQuantity } from '../../lib/format'
import { Card } from '../ui/Card'
import { ErrorState, LoadingState } from '../ui/States'
import { QUESTIONS } from '../example/TargetAnswerCard'

const MAX_RUNS = 4

type Loaded = { status: 'idle' } | { status: 'loading' } | { status: 'done'; runs: DemoRun[] } | { status: 'error'; error: ApiError }

/** Pick up to four recorded runs and see each against the exact answers. It never ranks them. */
export function RunComparison({ rows }: { rows: DemoRunRow[] }) {
  const usable = rows.filter((r) => r.verified)
  const [chosen, setChosen] = useState<string[]>([])
  const [loaded, setLoaded] = useState<Loaded>({ status: 'idle' })

  useEffect(() => {
    if (chosen.length === 0) {
      setLoaded({ status: 'idle' })
      return
    }
    const controller = new AbortController()
    setLoaded({ status: 'loading' })
    Promise.all(chosen.map((id) => getDemoRun(id, controller.signal)))
      .then((runs) => {
        if (!controller.signal.aborted) setLoaded({ status: 'done', runs })
      })
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setLoaded({ status: 'error', error: cause instanceof ApiError ? cause : new ApiError(String(cause), 'network') })
        }
      })
    return () => controller.abort()
  }, [chosen])

  function toggle(id: string) {
    setChosen((current) => (current.includes(id) ? current.filter((x) => x !== id) : current.length < MAX_RUNS ? [...current, id] : current))
  }

  return (
    <Card
      title="Compare your runs"
      subtitle={`Tick up to ${MAX_RUNS} runs. This does not rank the methods.`}
    >
      {usable.length === 0 ? (
        <p className="text-sm text-slate-600">You have no runs yet. Make some in Run a test.</p>
      ) : (
        <fieldset className="mb-4">
          <legend className="sr-only">Runs to compare</legend>
          <ul className="grid gap-2 md:grid-cols-2">
            {usable.map((r) => {
              const id = r.run_id
              const disabled = !chosen.includes(id) && chosen.length >= MAX_RUNS
              return (
                <li key={id}>
                  <label className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-sm ${disabled ? 'opacity-50' : 'cursor-pointer hover:bg-slate-50'}`}>
                    <input type="checkbox" checked={chosen.includes(id)} disabled={disabled} onChange={() => toggle(id)} />
                    <span>
                      <span className="font-medium text-slate-900">{r.method_label}</span>
                      <span className="text-slate-600">
                        {' '}· {formatCount(r.samples_per_replicate ?? 0)} × {r.replicates}{r.created_utc ? ` · ${formatDateTime(r.created_utc)}` : ''}
                      </span>
                    </span>
                  </label>
                </li>
              )
            })}
          </ul>
        </fieldset>
      )}

      <div aria-live="polite">
        {loaded.status === 'loading' && <LoadingState label="Loading the chosen runs…" />}
        {loaded.status === 'error' && <ErrorState error={loaded.error} title="Could not load the chosen runs" />}
        {loaded.status === 'done' && <ComparisonTable runs={loaded.runs} />}
        {loaded.status === 'idle' && usable.length > 0 && <p className="text-sm text-slate-500">Tick a run to see it here.</p>}
      </div>
    </Card>
  )
}

function ComparisonTable({ runs }: { runs: DemoRun[] }) {
  const first = runs[0]
  if (!first) return null
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[40rem] text-left text-sm">
        <caption className="sr-only">Each chosen run against the exact answers</caption>
        <thead>
          <tr className="border-b border-slate-200 align-bottom text-xs text-slate-500">
            <th scope="col" className="py-2 pr-4 font-medium uppercase tracking-wide">Question</th>
            <th scope="col" className="py-2 pr-4 font-medium uppercase tracking-wide">Exact answer</th>
            {runs.map((run) => (
              <th key={run.run_id} scope="col" className="py-2 pr-4 font-medium">
                <span className="block text-slate-900">{run.method_label}</span>
                <span className="block font-normal">{formatCount(run.samples_per_replicate)} × {run.replicates}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {first.targets.map((target, row) => (
            <tr key={target.key} className="border-b border-slate-100 align-top">
              <th scope="row" className="py-2 pr-4 font-normal">
                <span className="text-xs font-semibold text-accent-700">{target.code}</span>
                <span className="block text-slate-900">{QUESTIONS[target.key] ?? target.name}</span>
              </th>
              <td className="py-2 pr-4 font-medium text-slate-900" data-testid={`compare-exact-${target.key}`}>
                {target.reference_lower === null ? '—' : formatQuantity(target.quantity, target.reference_lower)}
              </td>
              {runs.map((run) => {
                const t = run.targets[row]
                return (
                  <td key={run.run_id} className="py-2 pr-4 text-slate-800" data-testid={`compare-${run.run_id}-${target.key}`}>
                    {t?.estimate == null ? '—' : formatQuantity(t.quantity, t.estimate)}
                    <span className="block text-xs text-slate-500">
                      typical error {t?.rmse == null ? '—' : formatQuantity(t.quantity, t.rmse)}
                    </span>
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
