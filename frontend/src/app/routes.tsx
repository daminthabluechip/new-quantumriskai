import type { RouteObject } from 'react-router'
import { AppLayout } from '../components/layout/AppLayout'
import { DashboardPage } from '../pages/DashboardPage'
import { DataManagementPage } from '../pages/DataManagementPage'
import { ExperimentHistoryPage } from '../pages/ExperimentHistoryPage'
import { NotFoundPage } from '../pages/NotFoundPage'
import { WorkedExamplePage } from '../pages/WorkedExamplePage'
import { ReportsPage } from '../pages/ReportsPage'
import { ResultsComparisonPage } from '../pages/ResultsComparisonPage'
import { ScenarioConfigurationPage } from '../pages/ScenarioConfigurationPage'
import { SimulationCenterPage } from '../pages/SimulationCenterPage'
import { TryYourOwnPage } from '../pages/TryYourOwnPage'

export const routes: RouteObject[] = [
  {
    path: '/',
    element: <AppLayout />,
    children: [
      { index: true, element: <DashboardPage /> },
      { path: 'example', element: <WorkedExamplePage /> },
      { path: 'try', element: <TryYourOwnPage /> },
      { path: 'data', element: <DataManagementPage /> },
      { path: 'scenarios', element: <ScenarioConfigurationPage /> },
      { path: 'simulation', element: <SimulationCenterPage /> },
      { path: 'results', element: <ResultsComparisonPage /> },
      { path: 'experiments', element: <ExperimentHistoryPage /> },
      { path: 'reports', element: <ReportsPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]
