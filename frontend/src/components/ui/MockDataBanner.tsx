/**
 * Mandatory label for any component that renders placeholder data from
 * src/mocks. Keeps demonstration content from being mistaken for real results.
 */
export const DEMO_DATA_DEFAULT_TEXT =
  'Demonstration data only: illustrative placeholder values in arbitrary units. Not an ADB benchmark result and not produced by any algorithm.'

export function MockDataBanner({ children }: { children?: string }) {
  return (
    <div
      role="note"
      aria-label="Demonstration data notice"
      className="mb-3 flex items-start gap-2 rounded-md border border-violet-200 bg-violet-50 px-3 py-2 text-xs text-violet-900"
    >
      <span className="shrink-0 rounded bg-violet-600 px-1.5 py-0.5 font-semibold tracking-wide text-white">DEMO DATA</span>
      <span>{children ?? DEMO_DATA_DEFAULT_TEXT}</span>
    </div>
  )
}
