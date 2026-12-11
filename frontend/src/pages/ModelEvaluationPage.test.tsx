import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import { phase21Routes } from '../tests/fixturesPhase21'
import { server } from '../tests/server'
import ModelEvaluationPage from './ModelEvaluationPage'

function renderPage() {
  return render(
    <MemoryRouter>
      <ModelEvaluationPage />
    </MemoryRouter>,
  )
}

describe('ModelEvaluationPage', () => {
  it('shows the active model and all five recorded models', async () => {
    renderPage()

    expect(
      await screen.findByRole('heading', { name: 'Model evaluation dashboard' }),
    ).toBeInTheDocument()
    expect(screen.getAllByText(/Original Random Forest is the currently active model/i).length).toBeGreaterThan(0)
    expect(screen.getAllByText('HistGradientBoosting').length).toBeGreaterThan(0)
    expect(screen.getAllByText(/better aggregate test metrics but was not approved/i).length).toBeGreaterThan(0)

    const table = await screen.findByRole('table', { name: /Model comparison/i })
    const rows = within(table).getAllByRole('row')
    expect(rows).toHaveLength(6) // one header + five models
    expect(within(table).getByText('Tuned Random Forest')).toBeInTheDocument()
    expect(within(table).getByText('Extra Trees')).toBeInTheDocument()
    expect(within(table).getByText('Gradient Boosting')).toBeInTheDocument()
    expect(screen.getAllByText(/Experimental · not approved/i).length).toBeGreaterThanOrEqual(4)
    expect(screen.getAllByText(/Active · approved/i).length).toBeGreaterThanOrEqual(1)
  })

  it('renders the comparison charts and the active model status in each chart', async () => {
    renderPage()

    const mae = await screen.findByRole('img', { name: /Test MAE\./i })
    expect(mae).toHaveAccessibleName(/Original Random Forest/)
    expect(screen.getByRole('img', { name: /Test RMSE\./i })).toBeInTheDocument()
    expect(screen.getByRole('img', { name: /Test R²\./i })).toBeInTheDocument()
    expect(screen.getByRole('img', { name: /Cross-validation MAE\./i })).toBeInTheDocument()
    expect(screen.getAllByRole('img', { name: /^Validation MAE\./i })).toHaveLength(1)
    expect(screen.getAllByText(/R² is explained variance, not prediction accuracy/i).length).toBeGreaterThan(0)
  })

  it('shows route, airline and cabin analysis without hiding the Economy regression', async () => {
    renderPage()

    expect(await screen.findByRole('table', { name: /Route-level/i })).toBeInTheDocument()
    expect(screen.getByRole('table', { name: /Airline-level/i })).toBeInTheDocument()
    expect(screen.getByRole('table', { name: /Cabin-level/i })).toBeInTheDocument()
    expect(screen.getByText('Kolkata-Chennai')).toBeInTheDocument()
    expect(screen.getByText('AirAsia')).toBeInTheDocument()
    expect(screen.getByText(/Under HistGradientBoosting, Economy MAE changes by/i)).toBeInTheDocument()
    expect(screen.getAllByText(/\+4.69%/).length).toBeGreaterThan(0)
    expect(screen.getByText(/recorded segment regression/i)).toBeInTheDocument()
  })

  it('uses recorded residuals and shows unavailable raw-data visualisations honestly', async () => {
    renderPage()

    expect(await screen.findByRole('img', { name: /Absolute error percentiles/i })).toBeInTheDocument()
    expect(screen.getByRole('img', { name: /Mean absolute error by actual price decile/i })).toBeInTheDocument()
    expect(screen.getAllByText(/Unavailable in this evidence set/i)).toHaveLength(2)
    expect(screen.getByText(/Phase 20 saved aggregate residual metrics/i)).toBeInTheDocument()
    expect(screen.getByText(/Per-row actual and predicted values were not persisted/i)).toBeInTheDocument()
    expect(screen.getAllByText(/Hyderabad–Bangalore Business/i).length).toBeGreaterThan(0)
  })

  it('renders experiment history and the Phase 20 provenance note', async () => {
    renderPage()

    expect(await screen.findByRole('table', { name: /Recorded Phase 20 experiments/i })).toBeInTheDocument()
    expect(screen.getByText(/not live training history/i)).toBeInTheDocument()
    expect(screen.getAllByText(/RandomizedSearchCV/i).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/test MAE/i).length).toBeGreaterThan(0)
  })

  it('shows dataset facts and limitations from the API', async () => {
    renderPage()

    expect(await screen.findByText(/3,00,153/)).toBeInTheDocument()
    expect(screen.getByText(/no per-row departure date/i)).toBeInTheDocument()
    expect(screen.getByText(/do not guarantee future fare accuracy/i)).toBeInTheDocument()
    expect(screen.getByText(/Dataset fingerprint \(SHA-256\)/i)).toBeInTheDocument()
  })

  it('surfaces an overview API error instead of rendering fabricated cards', async () => {
    server.use(
      http.get('/api/v1/model-evaluation/overview', () =>
        HttpResponse.json(
          {
            success: false,
            error: { code: 'EVALUATION_DATA_UNAVAILABLE', message: 'Evaluation evidence is unavailable.' },
            request_id: 'req-phase21',
          },
          { status: 503 },
        ),
      ),
    )
    renderPage()

    expect(await screen.findByRole('alert')).toHaveTextContent(/Evaluation evidence is unavailable/i)
    expect(screen.queryByText(/Original test MAE/i)).not.toBeInTheDocument()
  })

  it('shows an empty route state when the recorded evidence has no match', async () => {
    server.use(
      http.get('/api/v1/model-evaluation/routes', () =>
        HttpResponse.json({ ...phase21Routes, total: 0, offset: 0, items: [] }),
      ),
    )
    renderPage()

    expect(await screen.findByText(/No route matches that search/i)).toBeInTheDocument()
    expect(screen.getByText(/Only routes recorded in the Phase 20 segment evidence/i)).toBeInTheDocument()
  })

  it('sends route search and sorting to the read-only API', async () => {
    const requested: string[] = []
    server.use(
      http.get('/api/v1/model-evaluation/routes', ({ request }) => {
        requested.push(new URL(request.url).search)
        return HttpResponse.json(phase21Routes)
      }),
    )
    renderPage()
    await screen.findByRole('table', { name: /Route-level/i })

    const user = userEvent.setup()
    await user.type(screen.getAllByPlaceholderText('Search by name…')[0]!, 'Delhi')

    await waitFor(() => expect(requested.some((search) => search.includes('search=Delhi'))).toBe(true))
  })

  it('keeps charts and tables accessible on the page', async () => {
    renderPage()
    await screen.findByRole('table', { name: /Model comparison/i })

    expect(screen.getAllByRole('img').every((image) => image.getAttribute('aria-label'))).toBe(true)
    expect(screen.getByRole('heading', { level: 1, name: 'Model evaluation dashboard' })).toBeInTheDocument()
    expect(screen.getAllByRole('table').every((table) => table.querySelector('caption'))).toBe(true)
    expect(document.querySelectorAll('.overflow-x-auto').length).toBeGreaterThan(0)
  })
})
