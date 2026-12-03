import { OwnDataForm } from '../components/own/OwnDataForm'
import { PageHeader } from '../components/ui/PageHeader'

export function TryYourOwnPage() {
  return (
    <>
      <PageHeader title="Try your own" description="Type your own sample numbers and press Calculate to get the five answers." />
      <OwnDataForm />
    </>
  )
}
