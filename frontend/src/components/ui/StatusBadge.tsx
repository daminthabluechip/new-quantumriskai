import type { ReactNode } from 'react'

export type Tone = 'good' | 'warning' | 'critical' | 'neutral' | 'info' | 'mock'

const TONES: Record<Tone, { box: string; dot: string }> = {
  good: { box: 'bg-emerald-50 text-emerald-800 ring-emerald-200', dot: 'bg-emerald-600' },
  warning: { box: 'bg-amber-50 text-amber-900 ring-amber-200', dot: 'bg-amber-500' },
  critical: { box: 'bg-red-50 text-red-800 ring-red-200', dot: 'bg-red-600' },
  neutral: { box: 'bg-slate-100 text-slate-700 ring-slate-200', dot: 'bg-slate-400' },
  info: { box: 'bg-accent-50 text-accent-700 ring-accent-100', dot: 'bg-accent-600' },
  mock: { box: 'bg-violet-50 text-violet-800 ring-violet-200', dot: 'bg-violet-500' },
}

/** Status is always shown as dot + text label, never colour alone. */
export function StatusBadge({ tone, children }: { tone: Tone; children: ReactNode }) {
  const t = TONES[tone]
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${t.box}`}>
      <span className={`size-1.5 rounded-full ${t.dot}`} aria-hidden="true" />
      {children}
    </span>
  )
}
