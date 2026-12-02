import type { EngineTargetResult } from '../../api/types'
import { formatPercent, formatUnits } from '../../lib/format'
import { StatusBadge } from '../ui/StatusBadge'

/** The question each target answers, in everyday words. Fixed text; it contains no numbers. */
const QUESTIONS: Record<string, string> = {
  expected_loss: 'On average, how much do the two bonds lose together?',
  joint_attachment: 'How likely is it that both bonds lose something?',
  exceedance: 'How likely is it that the total loss goes above the line?',
  stop_loss: 'How much goes over the line, on average?',
  both_exhausted: 'How likely is it that both bonds lose everything?',
}

export interface AnswerContext {
  threshold: number | null
  termYears: number
}

function show(result: EngineTargetResult, amount: number): string {
  return result.quantity === 'probability' ? formatPercent(amount) : formatUnits(amount)
}

function years(termYears: number): string {
  return `${termYears} ${termYears === 1 ? 'year' : 'years'}`
}

/** A sentence built only from the engine's numbers. Nothing is calculated here. */
function sentence(result: EngineTargetResult, context: AnswerContext): string {
  const line = context.threshold === null ? '' : formatUnits(context.threshold)
  if (result.status === 'not_computed') {
    return 'Not calculated. This answer needs a line (threshold). Choose one above and press Recalculate.'
  }
  if (result.status === 'bounded' && result.lower !== null && result.upper !== null) {
    const unknown = result.omitted_mass_used === null ? 'some' : formatPercent(result.omitted_mass_used)
    return `There is no single answer, because ${unknown} of the chances are not listed. The true answer is somewhere between ${show(result, result.lower)} and ${show(result, result.upper)}.`
  }
  const value = result.value
  if (value === null) return 'No answer.'
  switch (result.key) {
    case 'expected_loss':
      return `Over ${years(context.termYears)}, the two bonds lose ${show(result, value)} together on average.`
    case 'joint_attachment':
      return `There is a ${show(result, value)} chance that both bonds lose something.`
    case 'exceedance':
      return `There is a ${show(result, value)} chance that the total loss is more than ${line}.`
    case 'stop_loss':
      return `Counting every possible outcome, the part of the loss above ${line} averages ${show(result, value)}.`
    case 'both_exhausted':
      return `There is a ${show(result, value)} chance that both bonds lose everything.`
    default:
      return `The answer is ${show(result, value)}.`
  }
}

function headline(result: EngineTargetResult): string {
  if (result.status === 'evaluated' && result.value !== null) return show(result, result.value)
  if (result.status === 'bounded' && result.lower !== null && result.upper !== null) {
    return `${show(result, result.lower)} to ${show(result, result.upper)}`
  }
  return '—'
}

const BADGES = {
  evaluated: { tone: 'good', label: 'Final answer' },
  bounded: { tone: 'warning', label: 'Only a range' },
  not_computed: { tone: 'neutral', label: 'Not calculated' },
} as const

export function TargetAnswerCard({ result, context }: { result: EngineTargetResult; context: AnswerContext }) {
  const badge = BADGES[result.status]
  return (
    <article
      aria-label={`${result.code}: ${result.name}`}
      className="flex flex-col rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
    >
      <p className="text-xs font-semibold text-accent-700">{result.code}</p>
      <h3 className="mt-0.5 text-sm font-semibold text-slate-900">{QUESTIONS[result.key] ?? result.name}</h3>
      <p className="mt-3 text-2xl font-semibold text-slate-900" data-testid={`answer-${result.key}`}>
        {headline(result)}
      </p>
      <div className="mt-1">
        <StatusBadge tone={badge.tone}>{badge.label}</StatusBadge>
      </div>
      <p className="mt-3 flex-1 text-sm text-slate-700">{sentence(result, context)}</p>
      <details className="mt-3 border-t border-slate-100 pt-2 text-xs text-slate-500">
        <summary className="cursor-pointer font-medium text-slate-600">What is this called?</summary>
        <p className="mt-1">
          {result.name}. In the specification it is written <span className="font-mono text-slate-700">{result.definition}</span>.
        </p>
      </details>
    </article>
  )
}
