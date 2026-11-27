import { Link } from 'react-router'
import { PageHeader } from '../components/ui/PageHeader'
import { EmptyState } from '../components/ui/States'

export function NotFoundPage() {
  return (
    <>
      <PageHeader title="Page not found" />
      <EmptyState
        title="This page does not exist"
        action={
          <Link to="/" className="text-sm font-medium text-accent-700 hover:underline">
            Go to the dashboard
          </Link>
        }
      />
    </>
  )
}
