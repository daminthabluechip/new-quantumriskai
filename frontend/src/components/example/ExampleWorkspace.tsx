import { useEffect, useState } from 'react'
import { evaluateEngine } from '../../api/endpoints'
import { ApiError } from '../../api/client'
import type { EngineExample, EngineRequest, EngineResponse } from '../../api/types'
import { formatPercent, formatUnits } from '../../lib/format'
import { Button } from '../ui/Button'
import { Card } from '../ui/Card'
import { ErrorState, LoadingState } from '../ui/States'
import { Glossary } from './Glossary'
import { ScenarioTable } from './ScenarioTable'
import { TargetAnswerCard } from './TargetAnswerCard'
import { TrustPanel } from './TrustPanel'

type Answer =
  | { status: 'loading' }
  | { status: 'success'; response: EngineResponse }
  | { status: 'error'; error: ApiError }

/** The cell with the smallest chance. Choosing it is not a risk calculation: no result depends on the choice here. */
function rarestCell(request: EngineRequest) {
  return request.cells.reduce((best, cell) => (cell.probability < best.probability ? cell : best))
}

function isWholeNumber(text: string): boolean {
  return /^\d+$/.test(text.trim())
}

/**
 * The controls and the live answers. Every number on screen comes from the backend: changing an input
 * sends a new request to the risk engine, and the answers are whatever it returns.
 */
export function ExampleWorkspace({ example }: { example: EngineExample }) {
  const [changed, setChanged] = useState<EngineRequest | null>(null)
  const request = changed ?? example.request
  const [draft, setDraft] = useState(String(example.request.threshold ?? ''))
  const [answer, setAnswer] = useState<Answer>({ status: 'success', response: example.response })

  useEffect(() => {
    if (changed === null) {
      setAnswer({ status: 'success', response: example.response })
      return
    }
    const controller = new AbortController()
    setAnswer({ status: 'loading' })
    evaluateEngine(changed, controller.signal)
      .then((response) => {
        if (!controller.signal.aborted) setAnswer({ status: 'success', response })
      })
      .catch((cause: unknown) => {
        if (controller.signal.aborted) return
        setAnswer({ status: 'error', error: cause instanceof ApiError ? cause : new ApiError(String(cause), 'network') })
      })
    return () => controller.abort()
  }, [changed, example])

  const [first, second] = request.bonds
  const canHide = request.omitted_mass === 0 && request.cells.length > 1

  function recalculate() {
    setChanged({ ...request, threshold: Number(draft) })
  }

  function removeLine() {
    setDraft('')
    setChanged({ ...request, threshold: null })
  }

  function hideRarest() {
    const cell = rarestCell(request)
    setChanged({
      ...request,
      cells: request.cells.filter((c) => c !== cell),
      omitted_mass: cell.probability,
    })
  }

  function startOver() {
    setDraft(String(example.request.threshold ?? ''))
    setChanged(null)
  }

  return (
    <div className="space-y-6">
      <div
        role="note"
        aria-label="Worked example notice"
        className="flex items-start gap-2 rounded-md border border-accent-100 bg-accent-50 px-3 py-2 text-sm text-accent-700"
      >
        <span className="shrink-0 rounded bg-accent-600 px-1.5 py-0.5 text-xs font-semibold tracking-wide text-white">
          MADE-UP NUMBERS
        </span>
        <span>
          The case below is invented to teach. The answers are calculated by the real risk engine, not typed in. It is not the ADB
          model and not a prediction.
        </span>
      </div>

      <Card title="1. The situation" subtitle={example.description}>
        <p className="mb-4 max-w-3xl text-sm text-slate-700">
          Two bonds, {first.name} and {second.name}. Bond {first.name} can lose up to {formatUnits(first.principal)} and bond{' '}
          {second.name} up to {formatUnits(second.principal)} over {request.term_years}{' '}
          {request.term_years === 1 ? 'year' : 'years'}. One unit is {request.unit.value} {request.unit.currency}, a code that is
          reserved for testing and is not real money. This table lists what could happen and how likely each outcome is.
        </p>
        <ScenarioTable request={request} />
      </Card>

      <Card title="2. Change something and watch the answers move" subtitle="Each change is sent to the risk engine, which calculates again.">
        <div className="flex flex-wrap items-end gap-x-6 gap-y-4">
          <div>
            <label htmlFor="threshold" className="block text-sm font-medium text-slate-800">
              The line (threshold T), in units
            </label>
            <p className="text-xs text-slate-500">A level of total loss you choose to watch.</p>
            <div className="mt-1 flex items-center gap-2">
              <input
                id="threshold"
                type="number"
                inputMode="numeric"
                min={0}
                step={1}
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                className="w-28 rounded-lg border border-slate-300 px-2 py-1.5 text-sm"
              />
              <Button variant="primary" onClick={recalculate} disabled={!isWholeNumber(draft)}>
                Recalculate
              </Button>
              <Button onClick={removeLine} disabled={request.threshold === null}>
                Remove the line
              </Button>
            </div>
          </div>
          <div>
            <p className="text-sm font-medium text-slate-800">What if we did not know everything?</p>
            <p className="text-xs text-slate-500">Hides the rarest outcome and treats its chance as unknown.</p>
            <div className="mt-1 flex items-center gap-2">
              <Button onClick={hideRarest} disabled={!canHide}>
                Hide the rarest outcome
              </Button>
              <Button variant="ghost" onClick={startOver} disabled={changed === null}>
                Back to the original
              </Button>
            </div>
          </div>
        </div>
        {request.omitted_mass > 0 && (
          <p className="mt-3 text-sm text-amber-900">
            {formatPercent(request.omitted_mass)} of the chances are now unknown, so some answers can only be a range.
          </p>
        )}
      </Card>

      <section aria-label="The five answers" aria-live="polite">
        <h2 className="mb-3 text-sm font-semibold text-slate-900">3. The five answers</h2>
        {answer.status === 'loading' && <LoadingState label="Asking the risk engine…" />}
        {answer.status === 'error' && (
          <ErrorState error={answer.error} title="The risk engine could not answer" onRetry={() => setChanged({ ...request })} />
        )}
        {answer.status === 'success' && (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {answer.response.results.map((result) => (
              <TargetAnswerCard
                key={result.key}
                result={result}
                context={{ threshold: answer.response.threshold, termYears: answer.response.term_years }}
              />
            ))}
          </div>
        )}
      </section>

      {answer.status === 'success' && (
        <Card title="4. How far can you trust this?" subtitle="Every answer carries these labels.">
          <TrustPanel response={answer.response} />
        </Card>
      )}

      <Card title="Words used on this page">
        <Glossary />
      </Card>
    </div>
  )
}
