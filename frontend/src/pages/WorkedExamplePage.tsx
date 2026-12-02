import { getEngineExample } from '../api/endpoints'
import { ExampleWorkspace } from '../components/example/ExampleWorkspace'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { ErrorState, SkeletonRows } from '../components/ui/States'
import { useApiResource } from '../hooks/useApiResource'

export function WorkedExamplePage() {
  const example = useApiResource(getEngineExample)

  return (
    <>
      <PageHeader
        title="Worked Example"
        description="A small made-up case, solved by the real risk engine. See what the five risk questions mean, then change the inputs and watch the answers change."
      />
      {example.status === 'loading' && (
        <Card>
          <SkeletonRows rows={5} />
        </Card>
      )}
      {example.status === 'error' && (
        <ErrorState error={example.error} title="Could not load the worked example" onRetry={example.reload} />
      )}
      {example.status === 'success' && <ExampleWorkspace example={example.data} />}
    </>
  )
}
