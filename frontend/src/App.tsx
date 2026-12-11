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
const FareCalendarPage = lazy(() => import('./pages/FareCalendarPage'))
const ExplainPage = lazy(() => import('./pages/ExplainPage'))
const HistoryPage = lazy(() => import('./pages/HistoryPage'))
const ModelPage = lazy(() => import('./pages/ModelPage'))
const ModelEvaluationPage = lazy(() => import('./pages/ModelEvaluationPage'))
const ModelResearchPage = lazy(() => import('./pages/ModelResearchPage'))
const RouteReliabilityPage = lazy(() => import('./pages/RouteReliabilityPage'))
const TemporalIntelligencePage = lazy(() => import('./pages/TemporalIntelligencePage'))
const StatusPage = lazy(() => import('./pages/StatusPage'))
const RouteOptimizerPage = lazy(() => import('./pages/RouteOptimizerPage'))
const AnomalyPage = lazy(() => import('./pages/AnomalyPage'))
const AlertsPage = lazy(() => import('./pages/AlertsPage'))
const EcoPage = lazy(() => import('./pages/EcoPage'))
const BatchPredictionPage = lazy(() => import('./pages/BatchPredictionPage'))
const DataIntelligencePage = lazy(() => import('./pages/DataIntelligencePage'))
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
          path="/fare-calendar"
          element={
            <Suspense fallback={<PageLoader label="Loading fare calendar" />}>
              <FareCalendarPage />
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
          path="/model-evaluation"
          element={
            <Suspense fallback={<PageLoader label="Loading model evaluation" />}>
              <ModelEvaluationPage />
            </Suspense>
          }
        />
        <Route
          path="/model-research"
          element={
            <Suspense fallback={<PageLoader label="Loading model research" />}>
              <ModelResearchPage />
            </Suspense>
          }
        />
        <Route
          path="/route-reliability"
          element={
            <Suspense fallback={<PageLoader label="Loading route reliability" />}>
              <RouteReliabilityPage />
            </Suspense>
          }
        />
        <Route
          path="/temporal-intelligence"
          element={
            <Suspense fallback={<PageLoader label="Loading temporal intelligence" />}>
              <TemporalIntelligencePage />
            </Suspense>
          }
        />
        <Route
          path="/route-optimizer"
          element={
            <Suspense fallback={<PageLoader label="Loading route optimizer" />}>
              <RouteOptimizerPage />
            </Suspense>
          }
        />
        <Route
          path="/anomalies"
          element={
            <Suspense fallback={<PageLoader label="Loading anomaly intelligence" />}>
              <AnomalyPage />
            </Suspense>
          }
        />
        <Route
          path="/alerts"
          element={
            <Suspense fallback={<PageLoader label="Loading alerts" />}>
              <AlertsPage />
            </Suspense>
          }
        />
        <Route
          path="/eco"
          element={
            <Suspense fallback={<PageLoader label="Loading eco intelligence" />}>
              <EcoPage />
            </Suspense>
          }
        />
        <Route
          path="/batch"
          element={
            <Suspense fallback={<PageLoader label="Loading batch upload" />}>
              <BatchPredictionPage />
            </Suspense>
          }
        />
        <Route
          path="/data-intelligence"
          element={
            <Suspense fallback={<PageLoader label="Loading data intelligence" />}>
              <DataIntelligencePage />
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
