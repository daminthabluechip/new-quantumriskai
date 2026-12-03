import { useRef, useState } from 'react'
import { ApiError } from '../../api/client'
import { evaluateEngine } from '../../api/endpoints'
import type { EngineResponse } from '../../api/types'
import { chanceTotal, checkInputs, EXAMPLE_INPUTS, MAX_ROWS, toRequest, type OutcomeRow, type OwnInputs } from '../../lib/ownData'
import { TargetAnswerCard } from '../example/TargetAnswerCard'
import { TrustPanel } from '../example/TrustPanel'
import { Button } from '../ui/Button'
import { Card } from '../ui/Card'
import { ErrorState, LoadingState } from '../ui/States'

type Answer =
  | { status: 'none' }
  | { status: 'loading' }
  | { status: 'success'; response: EngineResponse }
  | { status: 'error'; error: ApiError }

const box = 'mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm'

function Field({ label, value, onChange, hint }: { label: string; value: string; onChange: (v: string) => void; hint?: string }) {
  return (
    <label className="text-sm font-medium text-slate-700">
      {label}
      <input className={box} value={value} onChange={(e) => onChange(e.target.value)} />
      {hint && <span className="mt-1 block text-xs font-normal text-slate-500">{hint}</span>}
    </label>
  )
}

/** The person's numbers go to the engine; every answer shown is what the engine returned. */
export function OwnDataForm() {
  const [inputs, setInputs] = useState<OwnInputs>(EXAMPLE_INPUTS)
  const [attempted, setAttempted] = useState(false)
  const [answer, setAnswer] = useState<Answer>({ status: 'none' })
  const nextId = useRef(EXAMPLE_INPUTS.rows.length + 1)
  const request = useRef<AbortController | null>(null)

  const problems = checkInputs(inputs)
  const total = chanceTotal(inputs)

  /** Any change removes the old answers, so they can never be read against different numbers. */
  function change(update: Partial<OwnInputs>) {
    request.current?.abort()
    setAnswer({ status: 'none' })
    setInputs((current) => ({ ...current, ...update }))
  }

  function changeRow(id: number, update: Partial<OutcomeRow>) {
    change({ rows: inputs.rows.map((r) => (r.id === id ? { ...r, ...update } : r)) })
  }

  async function calculate(event: React.FormEvent) {
    event.preventDefault()
    setAttempted(true)
    if (problems.length > 0) return
    request.current?.abort()
    const controller = new AbortController()
    request.current = controller
    setAnswer({ status: 'loading' })
    try {
      const response = await evaluateEngine(toRequest(inputs), controller.signal)
      if (!controller.signal.aborted) setAnswer({ status: 'success', response })
    } catch (cause) {
      if (controller.signal.aborted) return
      setAnswer({ status: 'error', error: cause instanceof ApiError ? cause : new ApiError(String(cause), 'network') })
    }
  }

  const nameA = inputs.nameA.trim() || 'A'
  const nameB = inputs.nameB.trim() || 'B'

  return (
    <div className="space-y-6">
      <form onSubmit={calculate} aria-label="Your numbers" noValidate className="space-y-6">
        <Card title="1. The two bonds">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Field label="Name of first bond" value={inputs.nameA} onChange={(v) => change({ nameA: v })} />
            <Field label="Amount of first bond" value={inputs.principalA} onChange={(v) => change({ principalA: v })} hint="The most it can lose, in whole units." />
            <Field label="Name of second bond" value={inputs.nameB} onChange={(v) => change({ nameB: v })} />
            <Field label="Amount of second bond" value={inputs.principalB} onChange={(v) => change({ principalB: v })} hint="The most it can lose, in whole units." />
            <Field label="Years" value={inputs.years} onChange={(v) => change({ years: v })} />
            <Field label="The line (threshold)" value={inputs.threshold} onChange={(v) => change({ threshold: v })} hint="A total loss to watch. Leave empty for none." />
          </div>
        </Card>

        <Card title="2. What could happen" subtitle="One row for each outcome: what each bond loses, and the chance of it.">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[32rem] text-left text-sm">
              <caption className="sr-only">Your outcomes</caption>
              <thead>
                <tr className="text-xs uppercase tracking-wide text-slate-500">
                  <th scope="col" className="py-1 pr-3 font-medium">Bond {nameA} loses</th>
                  <th scope="col" className="py-1 pr-3 font-medium">Bond {nameB} loses</th>
                  <th scope="col" className="py-1 pr-3 font-medium">Chance (%)</th>
                  <th scope="col" className="py-1 font-medium"><span className="sr-only">Remove</span></th>
                </tr>
              </thead>
              <tbody>
                {inputs.rows.map((row, index) => (
                  <tr key={row.id}>
                    <td className="py-1 pr-3">
                      <input className={box} aria-label={`Outcome ${index + 1}: first bond loss`} value={row.lossA} onChange={(e) => changeRow(row.id, { lossA: e.target.value })} />
                    </td>
                    <td className="py-1 pr-3">
                      <input className={box} aria-label={`Outcome ${index + 1}: second bond loss`} value={row.lossB} onChange={(e) => changeRow(row.id, { lossB: e.target.value })} />
                    </td>
                    <td className="py-1 pr-3">
                      <input className={box} aria-label={`Outcome ${index + 1}: chance`} value={row.chance} onChange={(e) => changeRow(row.id, { chance: e.target.value })} />
                    </td>
                    <td className="py-1 text-right">
                      <Button variant="ghost" aria-label={`Remove outcome ${index + 1}`} onClick={() => change({ rows: inputs.rows.filter((r) => r.id !== row.id) })}>
                        Remove
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="mt-3 flex flex-wrap items-end justify-between gap-4">
            <div className="flex gap-2">
              <Button
                disabled={inputs.rows.length >= MAX_ROWS}
                onClick={() => change({ rows: [...inputs.rows, { id: nextId.current++, lossA: '', lossB: '', chance: '' }] })}
              >
                Add outcome
              </Button>
              <Button variant="ghost" onClick={() => { setAttempted(false); change(EXAMPLE_INPUTS) }}>
                Fill with the example
              </Button>
            </div>
            <div className="w-56">
              <Field label="Unknown chance (%)" value={inputs.unknown} onChange={(v) => change({ unknown: v })} hint="Part you cannot describe. Usually 0." />
            </div>
          </div>
          <p className="mt-2 text-sm text-slate-600" data-testid="chance-total">
            Chances add up to: {total === null ? '—' : `${Number(total.toFixed(6))}%`} (must be 100%)
          </p>
        </Card>

        <Card title="3. Calculate">
          <label className="flex items-start gap-2 text-sm text-slate-700">
            <input type="checkbox" className="mt-1" checked={inputs.confirmed} onChange={(e) => change({ confirmed: e.target.checked })} />
            <span>These are made-up or sample numbers. Nothing real or confidential.</span>
          </label>
          {attempted && problems.length > 0 && (
            <div role="alert" aria-label="Please fix" className="mt-3 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
              <p className="font-medium">Please fix:</p>
              <ul className="list-disc pl-5">
                {problems.map((problem) => (
                  <li key={problem}>{problem}</li>
                ))}
              </ul>
            </div>
          )}
          <div className="mt-4 flex justify-end">
            <Button type="submit" variant="primary" disabled={answer.status === 'loading'}>
              Calculate
            </Button>
          </div>
        </Card>
      </form>

      <section aria-label="Your answers" aria-live="polite">
        {answer.status === 'loading' && <LoadingState label="Calculating…" />}
        {answer.status === 'error' && <ErrorState error={answer.error} title="Could not calculate" />}
        {answer.status === 'success' && (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {answer.response.results.map((result) => (
                <TargetAnswerCard
                  key={result.key}
                  result={result}
                  context={{ threshold: answer.response.threshold, termYears: answer.response.term_years }}
                />
              ))}
            </div>
            <Card title="About these numbers">
              <TrustPanel response={answer.response} />
            </Card>
          </div>
        )}
      </section>
    </div>
  )
}
