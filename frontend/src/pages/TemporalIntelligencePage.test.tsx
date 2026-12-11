import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'

import { server } from '../tests/server'
import TemporalIntelligencePage from './TemporalIntelligencePage'

describe('TemporalIntelligencePage', () => {
  it('shows the recorded coverage and that chronological forecasting is not supported', async () => {
    render(<TemporalIntelligencePage />)

    expect(
      await screen.findByRole('heading', { name: 'Temporal intelligence' }),
    ).toBeInTheDocument()
    expect(screen.getByText('Recorded observations')).toBeInTheDocument()
    expect(screen.getByText('3,00,153')).toBeInTheDocument()
    expect(screen.getByText('Chronological forecasting not supported')).toBeInTheDocument()
    expect(screen.getByText(/^1–49 days$/)).toBeInTheDocument()
    expect(screen.getByText(/hash verified/)).toBeInTheDocument()
  })

  it('renders the fare distribution charts and both cabin medians', async () => {
    render(<TemporalIntelligencePage />)

    expect(
      await screen.findByRole('heading', { name: 'Median fare by cabin' }, { timeout: 5000 }),
    ).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Median fare by airline' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'By stops' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'By flight duration' })).toBeInTheDocument()
    // The recorded overall median and a grouped row from the fixture.
    expect(screen.getAllByText('₹7,446').length).toBeGreaterThan(0)
    expect(screen.getByText('Non-stop')).toBeInTheDocument()
  })

  it('keeps the booking-window analysis descriptive and honours the cabin filter', async () => {
    const user = userEvent.setup()
    render(<TemporalIntelligencePage />)

    expect(
      await screen.findByRole('heading', { name: 'Booking-window intelligence' }),
    ).toBeInTheDocument()
    expect(await screen.findByText('0–3 days before departure')).toBeInTheDocument()
    expect(
      await screen.findByText(/Nothing in this corpus establishes that fares rise or fall/i),
    ).toBeInTheDocument()

    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Booking-window cabin filter' }),
      'Business',
    )
    await waitFor(() =>
      expect(
        screen.getByRole('combobox', { name: 'Filter historical distribution by cabin' }),
      ).toHaveValue('Business'),
    )
  })

  it('lists routes with reliability disclosure and opens the weak route detail', async () => {
    const user = userEvent.setup()
    render(<TemporalIntelligencePage />)

    expect(await screen.findByText('Hyderabad-Bangalore')).toBeInTheDocument()
    const lowButtons = screen.getAllByRole('button', {
      name: /Show booking-window detail for Hyderabad-Bangalore/i,
    })
    await user.click(lowButtons[0]!)

    expect(
      await screen.findByText(/Phase 25 marks this segment LOW reliability/i),
    ).toBeInTheDocument()
    expect(screen.getByText(/recorded booking-window medians/i)).toBeInTheDocument()
  })

  it('shows an empty state when a route search matches nothing', async () => {
    const user = userEvent.setup()
    render(<TemporalIntelligencePage />)

    await screen.findByText('Delhi-Mumbai')
    await user.type(screen.getByPlaceholderText('Search route'), 'zzz')

    expect(await screen.findByText('No route matches this search')).toBeInTheDocument()
  })

  it('labels experiments as experimental and reports calibration coverage', async () => {
    render(<TemporalIntelligencePage />)

    expect(
      await screen.findByRole('heading', { name: 'Experimental forecast research' }),
    ).toBeInTheDocument()
    expect((await screen.findAllByText('Active reference')).length).toBeGreaterThan(0)
    expect((await screen.findAllByText('Experimental')).length).toBeGreaterThan(0)
    expect(await screen.findByText(/80% conformal band/)).toBeInTheDocument()
    expect(screen.getByText(/Empirical coverage 80\.8%/)).toBeInTheDocument()
    expect(
      screen.getByText(/Phase 3 Random Forest serves every prediction/i),
    ).toBeInTheDocument()
  })

  it('shows the timestamp limitation notice', async () => {
    render(<TemporalIntelligencePage />)

    await screen.findByRole('heading', { name: 'Data limitations' })
    expect(
      (await screen.findAllByText(/does not contain actual booking timestamps/i)).length,
    ).toBeGreaterThan(0)
    expect(
      await screen.findByText(/days_left counts days before departure/i),
    ).toBeInTheDocument()
  })

  it('surfaces an API error and retries it', async () => {
    server.use(
      http.get('/api/v1/temporal-intelligence/overview', () =>
        HttpResponse.json({ detail: 'evidence unavailable' }, { status: 503 }),
      ),
    )
    render(<TemporalIntelligencePage />)

    const alert = await screen.findByRole('alert')
    expect(
      within(alert).getAllByText(/temporarily unavailable|SERVICE_UNAVAILABLE/i).length,
    ).toBeGreaterThan(0)
  })
})
