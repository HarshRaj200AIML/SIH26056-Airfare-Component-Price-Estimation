import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'

import { server } from '../tests/server'
import RouteReliabilityPage from './RouteReliabilityPage'

describe('RouteReliabilityPage', () => {
  it('shows the measured coverage, weak routes and that the active model is unchanged', async () => {
    render(<RouteReliabilityPage />)

    expect(await screen.findByRole('heading', { name: 'Route reliability' })).toBeInTheDocument()
    expect(screen.getByText(/Active model unchanged/i)).toBeInTheDocument()
    expect(screen.getByText('Routes evaluated')).toBeInTheDocument()
    expect(screen.getByText('30')).toBeInTheDocument()
    expect(screen.getByText('Weak routes')).toBeInTheDocument()
    expect(screen.getAllByText('4').length).toBeGreaterThan(0)
    expect(screen.getByText(/evidence phase25-v1\.0\.0/)).toBeInTheDocument()
  })

  it('renders the conformal study with widths and measured coverage', async () => {
    render(<RouteReliabilityPage />)

    await screen.findByText('Global evaluation and calibration')
    expect(screen.getByText('83.42%')).toBeInTheDocument() // Economy 80% measured coverage
    expect(screen.getByText('78.39%')).toBeInTheDocument() // Business 80%
    expect(screen.getByText(/not a guaranteed airfare range/i)).toBeInTheDocument()
  })

  it('lists routes with their reliability category and small-sample labels', async () => {
    render(<RouteReliabilityPage />)

    expect(await screen.findByRole('button', { name: /Show details for Hyderabad-Bangalore/i }))
      .toBeInTheDocument()
    expect(screen.getByText('Delhi-Mumbai')).toBeInTheDocument()
    // LOW badge for the weak route (the page renders one per row plus the explanation card).
    expect(screen.getAllByText('low').length).toBeGreaterThan(0)
  })

  it('opens the route details with warnings and the cabin breakdown', async () => {
    const user = userEvent.setup()
    render(<RouteReliabilityPage />)

    await user.click(
      await screen.findByRole('button', { name: /Show details for Hyderabad-Bangalore/i }),
    )

    await waitFor(() =>
      expect(screen.getByText(/This route is a weak segment/i)).toBeInTheDocument(),
    )
    expect(screen.getByText(/systematically over-predicts this route/i)).toBeInTheDocument()
    expect(screen.getAllByText('Business').length).toBeGreaterThan(0)
    expect(screen.getAllByText(/9,970/).length).toBeGreaterThan(0) // Business half-width
  })

  it('filters the route table with the search field', async () => {
    const user = userEvent.setup()
    render(<RouteReliabilityPage />)

    await screen.findByText('Delhi-Mumbai')
    await user.type(screen.getByLabelText('Search routes'), 'delhi')

    await waitFor(() =>
      expect(
        screen.queryByRole('button', { name: /Show details for Hyderabad-Bangalore/i }),
      ).not.toBeInTheDocument(),
    )
    expect(
      screen.getByRole('button', { name: /Show details for Delhi-Mumbai/i }),
    ).toBeInTheDocument()
  })

  it('discloses the Hyderabad–Bangalore Business weakness honestly', async () => {
    render(<RouteReliabilityPage />)

    await screen.findByText(/Hyderabad–Bangalore Business/i)
    expect(screen.getByText(/98\.0%\s*of rows over-predicted/i)).toBeInTheDocument()
    expect(screen.getByText(/7\.76%/)).toBeInTheDocument()
    expect(screen.getByText(/disclosed, not fixed/i)).toBeInTheDocument()
  })

  it('never presents the category as a probability', async () => {
    render(<RouteReliabilityPage />)

    await screen.findByText('Route comparison')
    expect(screen.getAllByText(/not probabilities/i).length).toBeGreaterThan(0)
    expect(screen.queryByText(/\d+% confident/i)).not.toBeInTheDocument()
  })

  it('keeps every table inside a horizontal scroll container (mobile overflow guard)', async () => {
    const { container } = render(<RouteReliabilityPage />)
    await screen.findByText('Route comparison')

    const tables = container.querySelectorAll('table')
    expect(tables.length).toBeGreaterThan(0)
    for (const table of tables) {
      const parent = table.parentElement
      expect(parent?.className ?? '').toMatch(/overflow-(x-)?auto/)
    }
  })

  it('shows a retryable error state when the evidence is unavailable', async () => {
    server.use(
      http.get('/api/v1/reliability/overview', () =>
        HttpResponse.json(
          {
            error: {
              code: 'RELIABILITY_DATA_UNAVAILABLE',
              message: 'The Phase 25 reliability evidence is unavailable.',
              details: {},
            },
          },
          { status: 503 },
        ),
      ),
    )
    render(<RouteReliabilityPage />)

    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /try again/i })).toBeInTheDocument()
  })
})
