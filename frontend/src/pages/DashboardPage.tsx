import { getCatalog, getVersion } from '../api/endpoints'
import type { ComponentState } from '../api/types'
import { IllustrativeLineChart } from '../components/charts/IllustrativeLineChart'
import { RefreshIcon } from '../components/icons'
import { CONNECTION_DISPLAY } from '../components/layout/BackendStatusPill'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { KpiCard } from '../components/ui/KpiCard'
import { PageHeader } from '../components/ui/PageHeader'
import { ErrorState, LoadingState, SkeletonRows } from '../components/ui/States'
import { StatusBadge, type Tone } from '../components/ui/StatusBadge'
import { useBackendStatus } from '../context/BackendStatusContext'
import { useApiResource } from '../hooks/useApiResource'
import { formatDateTime, formatDuration, humanize } from '../lib/format'
import { ILLUSTRATIVE_BUDGET_SERIES } from '../mocks/illustrative'

const COMPONENT_TONE: Record<ComponentState, Tone> = {
  ok: 'good',
  unavailable: 'critical',
  not_configured: 'neutral',
  not_implemented: 'neutral',
}

function BackendConnectionCard() {
  const { state, health, error, lastChecked, latencyMs, refresh } = useBackendStatus()
  const display = CONNECTION_DISPLAY[state]

  return (
    <Card
      title="Backend connection"
      subtitle="Live result of GET /api/v1/health, re-checked every 30 seconds"
      actions={
        <Button variant="secondary" onClick={refresh} icon={<RefreshIcon width={16} height={16} />}>
          Check now
        </Button>
      }
    >
      <div data-testid="backend-connection-card">
        <div className="flex flex-wrap items-center gap-3">
          <StatusBadge tone={display.tone}>{display.label}</StatusBadge>
          {latencyMs !== undefined && <span className="tabular text-xs text-slate-500">{latencyMs} ms</span>}
          {lastChecked && <span className="text-xs text-slate-500">Last checked {formatDateTime(lastChecked)}</span>}
        </div>

        {state === 'checking' && <LoadingState label="Contacting the API…" />}
        {state === 'unreachable' && error && (
          <div className="mt-4">
            <ErrorState error={error} onRetry={refresh} title="Backend unreachable" />
          </div>
        )}
        {health && state !== 'unreachable' && (
          <dl className="mt-4 grid grid-cols-2 gap-x-6 gap-y-3 text-sm sm:grid-cols-4">
            <div>
              <dt className="text-xs text-slate-500">Service</dt>
              <dd className="font-medium">{health.service}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Version</dt>
              <dd className="tabular font-medium">{health.version}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Environment</dt>
              <dd className="font-medium">{humanize(health.environment)}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Uptime</dt>
              <dd className="tabular font-medium">{formatDuration(health.uptime_seconds)}</dd>
            </div>
          </dl>
        )}
        {health && state !== 'unreachable' && (
          <ul className="mt-4 divide-y divide-slate-100 rounded-lg border border-slate-100">
            {health.components.map((c) => (
              <li key={c.name} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm">
                <span className="font-medium text-slate-700">{humanize(c.name)}</span>
                <span className="flex items-center gap-2">
                  {c.detail && <span className="hidden text-xs text-slate-500 md:inline">{c.detail}</span>}
                  <StatusBadge tone={COMPONENT_TONE[c.status]}>{humanize(c.status)}</StatusBadge>
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  )
}

function EnvironmentCard() {
  const version = useApiResource(getVersion)
  return (
    <Card title="Runtime versions" subtitle="GET /api/v1/version">
      {version.status === 'loading' && <SkeletonRows rows={4} />}
      {version.status === 'error' && <ErrorState error={version.error} onRetry={version.reload} />}
      {version.status === 'success' && (
        <dl className="grid grid-cols-2 gap-y-2 text-sm">
          <dt className="text-slate-500">Python</dt>
          <dd className="tabular text-right font-medium">{version.data.python_version}</dd>
          <dt className="text-slate-500">API</dt>
          <dd className="tabular text-right font-medium">{version.data.api_version}</dd>
          {Object.entries(version.data.dependencies).map(([name, v]) => (
            <div key={name} className="contents">
              <dt className="text-slate-500">{name}</dt>
              <dd className="tabular text-right font-medium">{v ?? 'not installed'}</dd>
            </div>
          ))}
        </dl>
      )}
    </Card>
  )
}

const ROADMAP: { stage: string; tone: Tone; label: string }[] = [
  { stage: 'Documentation and review', tone: 'good', label: 'Complete' },
  { stage: 'Application foundation (API + UI shell)', tone: 'info', label: 'In progress' },
  { stage: 'Phase 0a · Engine foundations', tone: 'neutral', label: 'Not started' },
  { stage: 'Phase 0b · ADB benchmark reproduction', tone: 'critical', label: 'Blocked pending official ADB materials' },
  { stage: 'Phase 0c · First tensor-network variant', tone: 'neutral', label: 'Not started' },
  { stage: 'Phase 1 · Research MVP', tone: 'neutral', label: 'Not started' },
]

export function DashboardPage() {
  const catalog = useApiResource(getCatalog)

  const kpis = (() => {
    if (catalog.status !== 'success') return null
    const { scenarios, risk_targets, modules } = catalog.data
    const mvp = modules.filter((m) => m.priority === 'MVP' || m.priority === 'MVP research')
    return {
      scenarios: `${scenarios.filter((s) => s.definition_status === 'defined').length} / ${scenarios.length}`,
      targets: `${risk_targets.filter((t) => t.implementation_status === 'implemented').length} / ${risk_targets.length}`,
      modules: `${mvp.filter((m) => m.implementation_status === 'implemented').length} / ${mvp.length}`,
    }
  })()

  return (
    <>
      <PageHeader
        title="Dashboard"
        description="Project status and live backend connectivity. No risk results exist yet: the risk algorithms are not implemented and the ADB benchmark material has not been received."
      />

      <section aria-label="Project status indicators" className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {catalog.status === 'error' ? (
          <div className="sm:col-span-2 xl:col-span-4">
            <ErrorState error={catalog.error} onRetry={catalog.reload} title="Could not load project catalog" />
          </div>
        ) : (
          <>
            <KpiCard label="Scenarios defined" value={kpis?.scenarios ?? '…'} hint="Definitions pending official material (G07)" />
            <KpiCard label="Risk targets implemented" value={kpis?.targets ?? '…'} hint="R1–R5 as defined in spec §4" />
            <KpiCard label="MVP modules implemented" value={kpis?.modules ?? '…'} hint="Eight MVP modules (spec §3)" />
            <KpiCard
              label="Benchmark reproduction"
              value={<StatusBadge tone="critical">Blocked</StatusBadge>}
              hint="Blocked pending official ADB materials (parameters, reference values, tolerances)"
            />
          </>
        )}
      </section>

      <div className="mb-6 grid gap-6 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <BackendConnectionCard />
        </div>
        <EnvironmentCard />
      </div>

      <div className="grid gap-6 xl:grid-cols-3">
        <Card title="Roadmap status" subtitle="From docs/development/implementation-roadmap.md">
          <ol className="space-y-3">
            {ROADMAP.map((r) => (
              <li key={r.stage} className="flex flex-col gap-1 text-sm">
                <span className="font-medium text-slate-800">{r.stage}</span>
                <span>
                  <StatusBadge tone={r.tone}>{r.label}</StatusBadge>
                </span>
              </li>
            ))}
          </ol>
        </Card>
        <div className="xl:col-span-2">
          <Card title="Chart layout preview" subtitle="Shows how accuracy-versus-budget charts will look once runs exist">
            <IllustrativeLineChart
              data={ILLUSTRATIVE_BUDGET_SERIES}
              series={[
                { key: 'a', label: 'Series A (placeholder)' },
                { key: 'b', label: 'Series B (placeholder)' },
              ]}
              xLabel="Evaluation budget (arbitrary units)"
              yLabel="Error (arbitrary units)"
              logX
            />
          </Card>
        </div>
      </div>
    </>
  )
}
