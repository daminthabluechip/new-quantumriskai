import { getCatalog } from '../api/endpoints'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { ErrorState, SkeletonRows } from '../components/ui/States'
import { StatusBadge } from '../components/ui/StatusBadge'
import { useApiResource } from '../hooks/useApiResource'
import { formatUsdMillions } from '../lib/format'

export function ScenarioConfigurationPage() {
  const catalog = useApiResource(getCatalog)

  return (
    <>
      <PageHeader
        title="Scenario Configuration"
        description="The five benchmark scenarios named in the specification. Their mathematical definitions are not in the specification and will be taken only from official ADB material."
      />

      {catalog.status === 'loading' && (
        <Card>
          <SkeletonRows rows={5} />
        </Card>
      )}
      {catalog.status === 'error' && <ErrorState error={catalog.error} onRetry={catalog.reload} />}
      {catalog.status === 'success' && (
        <div className="grid gap-6">
          <Card title="ADB benchmark configuration" subtitle="Specification §4. Test fixtures, not product forecasts.">
            <dl className="grid gap-x-8 gap-y-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <dt className="text-xs text-slate-500">Countries</dt>
                <dd className="font-medium">{catalog.data.benchmark.countries.join(', ')}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Principal per country</dt>
                <dd className="font-medium">{formatUsdMillions(catalog.data.benchmark.principal_per_country_usd)}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Earthquake / precipitation</dt>
                <dd className="font-medium">
                  {formatUsdMillions(catalog.data.benchmark.earthquake_component_usd)} /{' '}
                  {formatUsdMillions(catalog.data.benchmark.precipitation_component_usd)}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Term</dt>
                <dd className="font-medium">{catalog.data.benchmark.term_years} years</dd>
              </div>
            </dl>
            <ul className="mt-4 list-disc space-y-1 pl-5 text-sm text-slate-600">
              {catalog.data.benchmark.notes.map((n) => (
                <li key={n}>{n}</li>
              ))}
            </ul>
          </Card>

          <section aria-label="Scenarios" className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {catalog.data.scenarios.map((s) => (
              <article key={s.key} className="flex flex-col rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h2 className="font-semibold text-slate-900">{s.name}</h2>
                    <p className="font-mono text-xs text-slate-500">{s.key}</p>
                  </div>
                  <StatusBadge tone="warning">Definition pending</StatusBadge>
                </div>
                <p className="mt-3 flex-1 text-sm text-slate-600">{s.note}</p>
                <div className="mt-4">
                  <Button disabled title="Scenario definitions require official ADB material">
                    Configure
                  </Button>
                </div>
              </article>
            ))}
          </section>

          <Card title="Information required before scenarios can be defined" subtitle="docs/research/adb-benchmark-gaps.md">
            <ul className="grid gap-2 text-sm text-slate-700 md:grid-cols-2">
              {catalog.data.benchmark.missing.map((m) => (
                <li key={m} className="flex gap-2">
                  <span className="mt-1.5 size-1.5 shrink-0 rounded-full bg-amber-500" aria-hidden="true" />
                  {m}
                </li>
              ))}
            </ul>
          </Card>
        </div>
      )}
    </>
  )
}
