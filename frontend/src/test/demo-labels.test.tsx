import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { mockApi, renderApp } from './utils'

/** Every screen that shows placeholder data must say so. */
describe('demonstration data labelling', () => {
  it('no longer offers a layout preview on the experiment history', async () => {
    mockApi()
    renderApp('/experiments')
    await screen.findByRole('heading', { level: 1, name: 'Past runs' })
    expect(screen.queryByRole('button', { name: /layout preview/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('note', { name: 'Demonstration data notice' })).not.toBeInTheDocument()
  })

  it('does not show demonstration data on pages without charts', async () => {
    mockApi()
    for (const path of ['/example', '/data', '/scenarios', '/simulation', '/experiments', '/results', '/reports']) {
      const { unmount } = renderApp(path)
      await screen.findByRole('heading', { level: 1 })
      expect(screen.queryByRole('note', { name: 'Demonstration data notice' })).not.toBeInTheDocument()
      unmount()
    }
  })
})
