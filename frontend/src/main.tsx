import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, RouterProvider } from 'react-router'
import { routes } from './app/routes'
import { BackendStatusProvider } from './context/BackendStatusContext'
import './index.css'

const router = createBrowserRouter(routes)

const rootElement = document.getElementById('root')
if (!rootElement) throw new Error('Root element #root not found')

createRoot(rootElement).render(
  <StrictMode>
    <BackendStatusProvider>
      <RouterProvider router={router} />
    </BackendStatusProvider>
  </StrictMode>,
)
