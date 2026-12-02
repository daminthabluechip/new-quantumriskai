import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { NAV_ITEMS } from '../app/navigation'
import { mockApi, renderApp } from './utils'

describe('application shell', () => {
  it('renders the sidebar with all eight pages', async () => {
    mockApi()
    renderApp('/')
    const nav = screen.getByRole('navigation', { name: 'Main navigation' })
    const links = within(nav).getAllByRole('link')
    expect(links.map((l) => l.textContent)).toEqual([
      'Dashboard',
      'Worked Example',
      'Data Management',
      'Scenario Configuration',
      'Simulation Center',
      'Results & Comparison',
      'Experiment History',
      'Reports',
    ])
    await screen.findAllByText('API connected')
  })

  it.each(NAV_ITEMS.map((item) => [item.path, item.label]))('renders the page at %s', async (path, label) => {
    mockApi()
    renderApp(path)
    expect(await screen.findByRole('heading', { level: 1, name: label })).toBeInTheDocument()
    await screen.findAllByText('API connected')
  })

  it('shows a not-found page for unknown routes', async () => {
    mockApi()
    renderApp('/does-not-exist')
    expect(await screen.findByRole('heading', { level: 1, name: 'Page not found' })).toBeInTheDocument()
  })

  it('navigates between pages from the sidebar', async () => {
    mockApi()
    renderApp('/')
    const nav = screen.getByRole('navigation', { name: 'Main navigation' })
    await userEvent.click(within(nav).getByRole('link', { name: 'Reports' }))
    expect(await screen.findByRole('heading', { level: 1, name: 'Reports' })).toBeInTheDocument()
  })

  it('opens and closes the mobile navigation drawer', async () => {
    mockApi()
    renderApp('/')
    await userEvent.click(screen.getByRole('button', { name: 'Open navigation' }))
    expect(screen.getByRole('dialog', { name: 'Navigation menu' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Close navigation' }))
    expect(screen.queryByRole('dialog', { name: 'Navigation menu' })).not.toBeInTheDocument()
  })
})
