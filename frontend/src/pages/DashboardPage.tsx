import { Link } from 'react-router'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'

const STEPS: { to: string; title: string; text: string }[] = [
  { to: '/example', title: '1. See how it works', text: 'A small example with two bonds, explained step by step.' },
  { to: '/simulation', title: '2. Run a test', text: 'Pick a method and press Run.' },
  { to: '/experiments', title: '3. Look at past runs', text: 'Every run you make is saved.' },
  { to: '/results', title: '4. Compare with the exact answers', text: 'See how close each run got.' },
  { to: '/reports', title: '5. Make a report', text: 'Print it or download the numbers.' },
]

export function DashboardPage() {
  return (
    <>
      <PageHeader
        title="Home"
        description="Try different ways of estimating the risk of losses on two bonds, then check each one against the exact answer."
      />

      <section aria-label="Try the demonstration" className="mb-6">
        <h2 className="mb-3 text-sm font-semibold text-slate-900">Get started in five steps</h2>
        <ol className="grid gap-3 md:grid-cols-2 xl:grid-cols-5">
          {STEPS.map((step) => (
            <li key={step.to}>
              <Link to={step.to} className="flex h-full flex-col rounded-xl border border-slate-200 bg-white p-4 shadow-sm hover:border-accent-600">
                <span className="text-sm font-semibold text-slate-900">{step.title}</span>
                <span className="mt-1 text-xs text-slate-600">{step.text}</span>
              </Link>
            </li>
          ))}
        </ol>
      </section>

      <Card title="Good to know">
        <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">
          <li>Every number here comes from an invented example, not from real data.</li>
          <li>Results are for analysis only. They are not a guaranteed payout.</li>
        </ul>
      </Card>
    </>
  )
}
