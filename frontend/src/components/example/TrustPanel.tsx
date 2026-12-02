import type { EngineResponse } from '../../api/types'
import { StatusBadge } from '../ui/StatusBadge'

/** Where the numbers come from and how far to trust them (specification section 13). */
export function TrustPanel({ response }: { response: EngineResponse }) {
  return (
    <div className="space-y-4 text-sm text-slate-700">
      <div className="flex flex-wrap items-center gap-2">
        <StatusBadge tone="info">Made-up numbers, real calculation</StatusBadge>
        {response.synthetic && <StatusBadge tone="neutral">Synthetic input</StatusBadge>}
      </div>
      <p>
        <strong className="text-slate-900">{response.use}</strong> These answers describe a made-up case. They are not a
        forecast and not the ADB benchmark.
      </p>
      <ul className="list-disc space-y-1 pl-5">
        {response.assumptions.map((line) => (
          <li key={line}>{line}</li>
        ))}
        <li>{response.bounds_note}</li>
        <li>The server re-calculates every answer from the inputs and checks it before sending it here.</li>
      </ul>
      <dl className="grid gap-x-6 gap-y-1 text-xs sm:grid-cols-[auto_1fr]">
        <dt className="font-medium text-slate-500">Engine version</dt>
        <dd>{response.model_version}</dd>
        <dt className="font-medium text-slate-500">Where the inputs come from</dt>
        <dd>{response.source}</dd>
      </dl>
      <details className="text-xs text-slate-500">
        <summary className="cursor-pointer font-medium text-slate-600">Technical fingerprints</summary>
        <p className="mt-1">Two codes that identify exactly these inputs and this answer, so they can be checked later.</p>
        <p className="mt-1 break-all font-mono">Inputs: {response.input_hash}</p>
        <p className="break-all font-mono">Answer: {response.seal}</p>
      </details>
    </div>
  )
}
