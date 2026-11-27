import type { ReactNode } from 'react'
import type { ApiError } from '../../api/client'
import { AlertIcon, InboxIcon, RefreshIcon } from '../icons'
import { Button } from './Button'

export function LoadingState({ label = 'Loading…' }: { label?: string }) {
  return (
    <div role="status" aria-live="polite" className="flex items-center gap-3 py-6 text-sm text-slate-500">
      <span className="size-4 animate-spin rounded-full border-2 border-slate-300 border-t-accent-600" aria-hidden="true" />
      {label}
    </div>
  )
}

/** Skeleton blocks for card grids while data loads. */
export function SkeletonRows({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-2" aria-hidden="true">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="h-4 animate-pulse rounded bg-slate-100" style={{ width: `${90 - i * 12}%` }} />
      ))}
    </div>
  )
}

interface EmptyStateProps {
  title: string
  description?: ReactNode
  icon?: ReactNode
  action?: ReactNode
}

export function EmptyState({ title, description, icon, action }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-slate-300 px-6 py-10 text-center">
      <div className="mb-3 rounded-full bg-slate-100 p-3 text-slate-500">{icon ?? <InboxIcon />}</div>
      <p className="text-sm font-medium text-slate-800">{title}</p>
      {description && <p className="mt-1 max-w-md text-sm text-slate-500">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function ErrorState({ error, onRetry, title = 'Could not load data' }: { error: ApiError; onRetry?: () => void; title?: string }) {
  return (
    <div role="alert" className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm">
      <AlertIcon className="mt-0.5 shrink-0 text-red-600" />
      <div className="min-w-0 flex-1">
        <p className="font-medium text-red-900">{title}</p>
        <p className="mt-0.5 text-red-800">{error.message}</p>
        {(error.status || error.requestId) && (
          <p className="mt-1 text-xs text-red-700">
            {error.status ? `HTTP ${error.status}` : null}
            {error.status && error.requestId ? ' · ' : null}
            {error.requestId ? `Request ID ${error.requestId}` : null}
          </p>
        )}
      </div>
      {onRetry && (
        <Button variant="secondary" onClick={onRetry} icon={<RefreshIcon width={16} height={16} />}>
          Retry
        </Button>
      )}
    </div>
  )
}
