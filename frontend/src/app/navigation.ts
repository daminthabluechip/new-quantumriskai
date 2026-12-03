import type { ComponentType, SVGProps } from 'react'
import { BookIcon, ChartIcon, CpuIcon, DashboardIcon, DatabaseIcon, HistoryIcon, ReportIcon, SlidersIcon } from '../components/icons'

export interface NavItem {
  path: string
  label: string
  icon: ComponentType<SVGProps<SVGSVGElement>>
}

export const NAV_ITEMS: NavItem[] = [
  { path: '/', label: 'Home', icon: DashboardIcon },
  { path: '/example', label: 'How it works', icon: BookIcon },
  { path: '/data', label: 'Data', icon: DatabaseIcon },
  { path: '/scenarios', label: 'Scenarios', icon: SlidersIcon },
  { path: '/simulation', label: 'Run a test', icon: CpuIcon },
  { path: '/results', label: 'Results', icon: ChartIcon },
  { path: '/experiments', label: 'Past runs', icon: HistoryIcon },
  { path: '/reports', label: 'Reports', icon: ReportIcon },
]
