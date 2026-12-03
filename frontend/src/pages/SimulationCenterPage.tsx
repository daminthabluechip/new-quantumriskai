import { getDemoModel } from '../api/endpoints'
import { SimulationWorkspace } from '../components/demo/SimulationWorkspace'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { ErrorState, SkeletonRows } from '../components/ui/States'
import { useApiResource } from '../hooks/useApiResource'

export function SimulationCenterPage() {
  const model = useApiResource(getDemoModel)

  return (
    <>
      <PageHeader
        title="Run a test"
        description="Pick a method and press Run. Then see how close it gets to the exact answer."
      />
      {model.status === 'loading' && (
        <Card>
          <SkeletonRows rows={5} />
        </Card>
      )}
      {model.status === 'error' && <ErrorState error={model.error} onRetry={model.reload} title="Could not load the example" />}
      {model.status === 'success' && <SimulationWorkspace model={model.data} />}
    </>
  )
}
