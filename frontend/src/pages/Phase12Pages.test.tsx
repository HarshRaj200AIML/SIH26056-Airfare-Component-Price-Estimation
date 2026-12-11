import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import { server } from '../tests/server'
import AlertsPage from './AlertsPage'
import AnomalyPage from './AnomalyPage'
import EcoPage from './EcoPage'
import RouteOptimizerPage from './RouteOptimizerPage'

function renderWithRouter(ui: React.ReactElement) {
  return render(<MemoryRouter>{ui}</MemoryRouter>)
}

/** Required fields render a decorative asterisk inside the label, hence the regex. */
function choose(label: string | RegExp, value: string) {
  const field = screen.getByLabelText(label) as HTMLSelectElement
  fireEvent.change(field, { target: { value } })
}

describe('RouteOptimizerPage', () => {
  it('posts the chosen itinerary and renders the ranked recommendation', async () => {
    let body: Record<string, unknown> | null = null
    server.events.on('request:start', async ({ request }) => {
      if (request.url.endsWith('/api/v1/routes/optimize')) {
        body = (await request.clone().json()) as Record<string, unknown>
      }
    })

    renderWithRouter(<RouteOptimizerPage />)

    await waitFor(() => expect(screen.getByLabelText(/^Origin city/)).toBeEnabled())
    choose(/^Origin city/, 'Delhi')
    choose(/^Destination city/, 'Mumbai')
    fireEvent.change(screen.getByLabelText('Budget (INR)'), { target: { value: '8000' } })
    fireEvent.click(screen.getByRole('button', { name: /compare routes/i }))

    expect(await screen.findByText(/is ₹1,415 under budget/i)).toBeInTheDocument()
    await waitFor(() => expect(body).not.toBeNull())
    expect(body).toMatchObject({
      source_city: 'Delhi',
      destination_city: 'Mumbai',
      budget: 8000,
      cabin: 'Economy',
    })
    expect(screen.getByText(/not a bookable itinerary|What this is not/i)).toBeInTheDocument()
  })
})

describe('AnomalyPage', () => {
  it('scores a supplied fare and labels the result statistical, not fraudulent', async () => {
    renderWithRouter(<AnomalyPage />)

    await waitFor(() => expect(screen.getByLabelText(/^Airline/)).toBeEnabled())
    choose(/^Airline/, 'IndiGo')
    choose(/^Origin/, 'Delhi')
    choose(/^Destination/, 'Mumbai')
    fireEvent.change(screen.getByLabelText(/^Fare to score/), { target: { value: '9500' } })
    fireEvent.click(screen.getByRole('button', { name: /detect anomaly/i }))

    expect(await screen.findByText('normal · high')).toBeInTheDocument()
    expect(screen.getByText(/1\.455/)).toBeInTheDocument()
    expect(screen.getByText('Delhi→Mumbai · IndiGo · Economy')).toBeInTheDocument()
    expect(screen.getByText(/Not fraud detection/i)).toBeInTheDocument()
  })
})

describe('AlertsPage', () => {
  it('lists stored alerts and discloses that email and live observations are inactive', async () => {
    renderWithRouter(<AlertsPage />)

    expect(await screen.findByText('Delhi–Mumbai under 4k')).toBeInTheDocument()
    expect(screen.getByText(/inactive \(no SMTP transport configured\)/i)).toBeInTheDocument()
    expect(screen.getByText(/No verified observation feed is configured/i)).toBeInTheDocument()
    expect(screen.getByText('Delhi → Mumbai below ₹4,000')).toBeInTheDocument()
  })
})

describe('EcoPage', () => {
  it('estimates emissions and shows the factor provenance and assumptions', async () => {
    renderWithRouter(<EcoPage />)

    await waitFor(() => expect(screen.getByLabelText(/^Origin/)).toBeEnabled())
    choose(/^Origin/, 'Delhi')
    choose(/^Destination/, 'Mumbai')
    fireEvent.click(screen.getByRole('button', { name: /estimate emissions/i }))

    expect((await screen.findAllByText('304.85 kg')).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/1,239.9 km/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/DESNZ \/ DEFRA 2024/).length).toBeGreaterThan(0)
    expect(
      screen.getAllByText(/Great-circle distance × 1.08 approximates the flown track/i).length,
    ).toBeGreaterThan(0)
  })
})
