import type { DemoRun } from '../../api/types'
import { formatQuantity } from '../../lib/format'
import { QUESTIONS } from '../example/TargetAnswerCard'

/** One run against the exact answers. Every number is the engine's; this only writes them out. */
export function RunResultsTable({ run }: { run: DemoRun }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[40rem] text-left text-sm">
        <caption className="sr-only">Each question: the exact answer and what this run found</caption>
        <thead>
          <tr className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
            <th scope="col" className="py-2 pr-4 font-medium">Question</th>
            <th scope="col" className="py-2 pr-4 font-medium">Exact answer</th>
            <th scope="col" className="py-2 pr-4 font-medium">This run found</th>
            <th scope="col" className="py-2 pr-4 font-medium">Likely range</th>
            <th scope="col" className="py-2 font-medium">Typical error</th>
          </tr>
        </thead>
        <tbody>
          {run.targets.map((t) => (
            <tr key={t.key} className="border-b border-slate-100 align-top" data-testid={`row-${t.key}`}>
              <th scope="row" className="py-2 pr-4 font-normal text-slate-900">
                {QUESTIONS[t.key] ?? t.name}
              </th>
              <td className="py-2 pr-4 font-medium text-slate-900" data-testid={`exact-${t.key}`}>
                {t.reference_status === 'evaluated' && t.reference_lower !== null ? formatQuantity(t.quantity, t.reference_lower) : '—'}
              </td>
              <td className="py-2 pr-4 text-slate-900" data-testid={`estimate-${t.key}`}>
                {t.estimate === null ? '—' : formatQuantity(t.quantity, t.estimate)}
              </td>
              <td className="py-2 pr-4 text-slate-700" data-testid={`interval-${t.key}`}>
                {t.interval ? `${formatQuantity(t.quantity, t.interval.lower)} to ${formatQuantity(t.quantity, t.interval.upper)}` : '—'}
              </td>
              <td className="py-2 text-slate-700" data-testid={`rmse-${t.key}`}>
                {t.rmse === null ? '—' : formatQuantity(t.quantity, t.rmse)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** A short reading guide that goes with every results table. */
export function HowToRead() {
  return (
    <ul className="list-disc space-y-1 pl-5 text-sm text-slate-600">
      <li>
        <strong className="text-slate-800">Exact answer:</strong> the true value for this example, found by checking every possibility.
      </li>
      <li>
        <strong className="text-slate-800">This run found:</strong> the average of the repeats.
      </li>
      <li>
        <strong className="text-slate-800">Likely range:</strong> where the true value probably lies. It is wrong about 1 time in 20.
      </li>
      <li>
        <strong className="text-slate-800">Typical error:</strong> how far a single repeat is off.
      </li>
    </ul>
  )
}
