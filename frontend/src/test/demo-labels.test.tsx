import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { mockApi, renderApp } from './utils'

/** Every screen that shows placeholder data must say so. */
describe('demonstration data labelling', () => {
  it('labels the experiment-history layout preview', async () => {
    mockApi()
    renderApp('/experiments')
    expect(screen.queryByRole('note', { name: 'Demonstration data notice' })).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Show layout preview' }))
    expect(screen.getByRole('note', { name: 'Demonstration data notice' })).toHaveTextContent('DEMO DATA')
  })

  it('does not show demonstration data on pages without charts', async () => {
    mockApi()
    for (const path of ['/example', '/data', '/scenarios', '/simulation', '/reports']) {
      const { unmount } = renderApp(path)
      await screen.findByRole('heading', { level: 1 })
      expect(screen.queryByRole('note', { name: 'Demonstration data notice' })).not.toBeInTheDocument()
      unmount()
    }
  })
})
