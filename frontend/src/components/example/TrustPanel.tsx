import type { EngineResponse } from '../../api/types'

/** Where the numbers come from and how far to trust them. */
export function TrustPanel({ response }: { response: EngineResponse }) {
  return (
    <div className="space-y-3 text-sm text-slate-700">
      <ul className="list-disc space-y-1 pl-5">
        <li>This is an invented example, not real data.</li>
        <li>
          {response.use} It is not a forecast.
        </li>
        <li>When part of the picture is unknown, an answer can only be a range, never a single number.</li>
      </ul>
      <details className="text-xs text-slate-500">
        <summary className="cursor-pointer font-medium text-slate-600">Technical details</summary>
        <dl className="mt-2 grid gap-x-6 gap-y-1 sm:grid-cols-[auto_1fr]">
          <dt className="font-medium text-slate-500">Software version</dt>
          <dd>{response.model_version}</dd>
          <dt className="font-medium text-slate-500">Where the inputs come from</dt>
          <dd>{response.source}</dd>
        </dl>
        <p className="mt-2 break-all font-mono">Inputs: {response.input_hash}</p>
        <p className="break-all font-mono">Answer: {response.seal}</p>
      </details>
    </div>
  )
}
