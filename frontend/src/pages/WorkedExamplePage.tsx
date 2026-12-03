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
        title="How it works"
        description="A small example, solved step by step. Change the inputs and watch the answers change."
      />
      {example.status === 'loading' && (
        <Card>
          <SkeletonRows rows={5} />
        </Card>
      )}
      {example.status === 'error' && (
        <ErrorState error={example.error} title="Could not load the example" onRetry={example.reload} />
      )}
      {example.status === 'success' && <ExampleWorkspace example={example.data} />}
    </>
  )
}
