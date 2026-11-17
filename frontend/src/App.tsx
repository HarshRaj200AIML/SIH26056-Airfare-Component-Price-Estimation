import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'

import AppShell from './components/layout/AppShell'
import { ErrorBoundary } from './components/ui/ErrorBoundary'
import { PageLoader } from './components/ui/Feedback'

// Route-level code splitting: the dashboard ships first, charts and history load on demand.
const DashboardPage = lazy(() => import('./pages/DashboardPage'))
const PredictPage = lazy(() => import('./pages/PredictPage'))
const ResultsPage = lazy(() => import('./pages/ResultsPage'))
const AdvicePage = lazy(() => import('./pages/AdvicePage'))
const ExplainPage = lazy(() => import('./pages/ExplainPage'))
const HistoryPage = lazy(() => import('./pages/HistoryPage'))
const ModelPage = lazy(() => import('./pages/ModelPage'))
const StatusPage = lazy(() => import('./pages/StatusPage'))
const NotFoundPage = lazy(() => import('./pages/NotFoundPage'))

export default function App() {
  return (
    <ErrorBoundary>
      <Routes>
      <Route element={<AppShell />}>
        <Route
          path="/"
          element={
            <Suspense fallback={<PageLoader label="Loading overview" />}>
              <DashboardPage />
            </Suspense>
          }
        />
        <Route
          path="/predict"
          element={
            <Suspense fallback={<PageLoader label="Loading prediction form" />}>
              <PredictPage />
            </Suspense>
          }
        />
        <Route
          path="/results"
          element={
            <Suspense fallback={<PageLoader label="Loading results" />}>
              <ResultsPage />
            </Suspense>
          }
        />
        <Route
          path="/advice"
          element={
            <Suspense fallback={<PageLoader label="Loading advisor" />}>
              <AdvicePage />
            </Suspense>
          }
        />
        <Route
          path="/explain"
          element={
            <Suspense fallback={<PageLoader label="Loading explanation" />}>
              <ExplainPage />
            </Suspense>
          }
        />
        <Route
          path="/history"
          element={
            <Suspense fallback={<PageLoader label="Loading history" />}>
              <HistoryPage />
            </Suspense>
          }
        />
        <Route
          path="/history/:id"
          element={
            <Suspense fallback={<PageLoader label="Loading history" />}>
              <HistoryPage />
            </Suspense>
          }
        />
        <Route
          path="/model"
          element={
            <Suspense fallback={<PageLoader label="Loading model card" />}>
              <ModelPage />
            </Suspense>
          }
        />
        <Route
          path="/status"
          element={
            <Suspense fallback={<PageLoader label="Loading status" />}>
              <StatusPage />
            </Suspense>
          }
        />
        <Route path="/dashboard" element={<Navigate to="/" replace />} />
        <Route
          path="*"
          element={
            <Suspense fallback={<PageLoader label="Loading" />}>
              <NotFoundPage />
            </Suspense>
          }
        />
      </Route>
      </Routes>
    </ErrorBoundary>
  )
}
