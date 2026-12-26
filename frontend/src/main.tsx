import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createHashRouter, Navigate, RouterProvider } from 'react-router-dom'
import { Layout } from './components/Layout'
import './index.css'
import { CredibilityPage } from './pages/Credibility'
import { JunctionPage } from './pages/Junction'
import { LearningPage } from './pages/Learning'
import { PortPage } from './pages/Port'
import { ScenariosPage } from './pages/Scenarios'
import { TruckPage } from './pages/Truck'

const qc = new QueryClient({ defaultOptions: { queries: { staleTime: 5_000, refetchOnWindowFocus: false, retry: false } } })
const router = createHashRouter([{
  element: <Layout />,
  children: [
    { path: '/junction', element: <JunctionPage /> },
    { path: '/port', element: <PortPage /> },
    { path: '/truck', element: <TruckPage /> },
    { path: '/learning', element: <LearningPage /> },
    { path: '/scenarios', element: <ScenariosPage /> },
    { path: '/credibility', element: <CredibilityPage /> },
    { path: '*', element: <Navigate to="/junction" replace /> },
  ],
}])

createRoot(document.getElementById('root')!).render(<StrictMode><QueryClientProvider client={qc}><RouterProvider router={router} /></QueryClientProvider></StrictMode>)
