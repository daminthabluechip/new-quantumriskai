import type { EngineRequest } from '../../api/types'
import { formatPercent } from '../../lib/format'

function lossText(loss: number, principal: number): string {
  if (loss === 0) return 'nothing'
  if (loss === principal) return `everything (${loss})`
  return String(loss)
}

function whatHappens(first: number, second: number, request: EngineRequest): string {
  const [a, b] = request.bonds
  if (first === 0 && second === 0) return 'Neither bond loses anything'
  if (first === a.principal && second === b.principal) return 'Both bonds lose everything'
  if (second === 0) return `Only ${a.name} loses something`
  if (first === 0) return `Only ${b.name} loses something`
  return 'Both bonds lose something'
}

/** Every outcome the example lists, with its chance. Chances are the inputs; nothing is calculated here. */
export function ScenarioTable({ request }: { request: EngineRequest }) {
  const [a, b] = request.bonds
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[32rem] text-left text-sm">
        <caption className="sr-only">Every outcome that is listed, and its chance</caption>
        <thead>
          <tr className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
            <th scope="col" className="py-2 pr-4 font-medium">What happens</th>
            <th scope="col" className="py-2 pr-4 font-medium">Bond {a.name} loses</th>
            <th scope="col" className="py-2 pr-4 font-medium">Bond {b.name} loses</th>
            <th scope="col" className="py-2 text-right font-medium">Chance</th>
          </tr>
        </thead>
        <tbody>
          {request.cells.map((cell) => (
            <tr key={`${cell.first_loss}-${cell.second_loss}`} className="border-b border-slate-100">
              <td className="py-2 pr-4 text-slate-900">{whatHappens(cell.first_loss, cell.second_loss, request)}</td>
              <td className="py-2 pr-4 text-slate-700">{lossText(cell.first_loss, a.principal)}</td>
              <td className="py-2 pr-4 text-slate-700">{lossText(cell.second_loss, b.principal)}</td>
              <td className="py-2 text-right font-medium text-slate-900">{formatPercent(cell.probability)}</td>
            </tr>
          ))}
          {request.omitted_mass > 0 && (
            <tr className="border-b border-amber-200 bg-amber-50">
              <td className="py-2 pr-4 font-medium text-amber-900" colSpan={3}>
                Not listed: we do not know what happens in this part
              </td>
              <td className="py-2 text-right font-medium text-amber-900">{formatPercent(request.omitted_mass)}</td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  )
}
