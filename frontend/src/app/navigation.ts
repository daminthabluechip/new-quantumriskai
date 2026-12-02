import type { ComponentType, SVGProps } from 'react'
import { BookIcon, ChartIcon, CpuIcon, DashboardIcon, DatabaseIcon, HistoryIcon, ReportIcon, SlidersIcon } from '../components/icons'

export interface NavItem {
  path: string
  label: string
  icon: ComponentType<SVGProps<SVGSVGElement>>
}

export const NAV_ITEMS: NavItem[] = [
  { path: '/', label: 'Dashboard', icon: DashboardIcon },
  { path: '/example', label: 'Worked Example', icon: BookIcon },
  { path: '/data', label: 'Data Management', icon: DatabaseIcon },
  { path: '/scenarios', label: 'Scenario Configuration', icon: SlidersIcon },
  { path: '/simulation', label: 'Simulation Center', icon: CpuIcon },
  { path: '/results', label: 'Results & Comparison', icon: ChartIcon },
  { path: '/experiments', label: 'Experiment History', icon: HistoryIcon },
  { path: '/reports', label: 'Reports', icon: ReportIcon },
]
