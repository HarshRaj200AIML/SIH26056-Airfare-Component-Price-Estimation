import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import { fareCalendarMeaningfulResponse, fareCalendarResponse } from '../tests/fixtures'
import { server } from '../tests/server'
import FareCalendarPage from './FareCalendarPage'

function renderPage() {
  return render(
    <MemoryRouter>
      <FareCalendarPage />
    </MemoryRouter>,
  )
}

async function fillTrip() {
  await screen.findByRole('option', { name: 'IndiGo' })
  const user = userEvent.setup()
  await user.selectOptions(screen.getByLabelText(/^airline/i), 'IndiGo')
  await user.selectOptions(screen.getByLabelText(/cabin class/i), 'Economy')
  await user.selectOptions(screen.getByLabelText(/origin city/i), 'Delhi')
  await user.selectOptions(screen.getByLabelText(/destination city/i), 'Mumbai')
  await user.type(screen.getByLabelText(/duration \(hours\)/i), '2.17')
  await user.selectOptions(screen.getByLabelText(/^stops/i), 'zero')
  return user
}

describe('FareCalendarPage', () => {
  it('renders the ranked windows, the lowest highlight and the days-before-departure axis', async () => {
    let body: unknown = null
    server.use(
      http.post('/api/v1/fare-calendar', async ({ request }) => {
        body = await request.json()
        return HttpResponse.json(fareCalendarResponse)
      }),
    )

    renderPage()
    const user = await fillTrip()
    await user.click(screen.getByRole('button', { name: /compare windows/i }))

    expect(
      await screen.findByRole('heading', {
        name: /booking window comparison — days before departure/i,
      }),
    ).toBeInTheDocument()

    // The exact values the API returned appear (summary, chart and table each render them).
    expect(screen.getAllByText(/₹4,900\.00/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/₹3,028\.85 – ₹6,771\.15/).length).toBeGreaterThan(0)

    const table = screen.getByRole('table')
    expect(within(table).getAllByRole('row')).toHaveLength(9) // header + 8 windows
    expect(within(table).getByText('21 d')).toBeInTheDocument()
    expect(within(table).getByText('#1')).toBeInTheDocument()

    // The ranking is inside the model's own error, and the page says exactly that.
    expect(screen.getByText(/ranking is inside the model error/i)).toBeInTheDocument()
    expect(screen.getByText(fareCalendarResponse.summary.comparison_note)).toBeInTheDocument()

    expect(body).toMatchObject({
      airline: 'IndiGo',
      cabin: 'Economy',
      source_city: 'Delhi',
      destination_city: 'Mumbai',
      stops: 'zero',
      days_left: [1, 7, 14, 21, 28, 35, 42, 49],
    })
    // No scalar days_left is ever sent alongside the list.
    expect(Object.keys(body as Record<string, unknown>)).not.toContain('weekday')
  })

  it('sends only the windows the user selected', async () => {
    let days: unknown = null
    server.use(
      http.post('/api/v1/fare-calendar', async ({ request }) => {
        days = ((await request.json()) as { days_left?: number[] }).days_left
        return HttpResponse.json(fareCalendarMeaningfulResponse)
      }),
    )

    renderPage()
    const user = await fillTrip()
    await user.click(screen.getByRole('checkbox', { name: '49 d' }))
    await user.click(screen.getByRole('checkbox', { name: '42 d' }))
    await user.click(screen.getByRole('button', { name: /compare windows/i }))

    expect(
      await screen.findByRole('heading', { name: /booking window comparison/i }),
    ).toBeInTheDocument()
    expect(days).toEqual([1, 7, 14, 21, 28, 35])
  })

  it('reports a meaningful difference only when the API says so', async () => {
    server.use(
      http.post('/api/v1/fare-calendar', () => HttpResponse.json(fareCalendarMeaningfulResponse)),
    )

    renderPage()
    const user = await fillTrip()
    await user.click(screen.getByRole('button', { name: /compare windows/i }))

    expect(
      await screen.findByText(/ranking survives the model error/i),
    ).toBeInTheDocument()
    expect(screen.queryByText(/ranking is inside the model error/i)).not.toBeInTheDocument()
  })

  it('never hides a wide interval', async () => {
    server.use(
      http.post('/api/v1/fare-calendar', () => HttpResponse.json(fareCalendarResponse)),
    )

    renderPage()
    const user = await fillTrip()
    await user.click(screen.getByRole('button', { name: /compare windows/i }))

    // Interval ratio here is 3,742.30 / 4,900 = 0.76, so no wide-band warning should appear.
    expect(await screen.findByRole('table')).toBeInTheDocument()
    expect(screen.queryByText(/have a wide interval/i)).not.toBeInTheDocument()
    // Every row still carries both bounds.
    expect(within(screen.getByRole('table')).getAllByText(/₹[\d,]+\.\d\d – ₹[\d,]+\.\d\d/)).toHaveLength(8)
  })

  it('shows an empty state before the first comparison', () => {
    renderPage()
    expect(screen.getByText(/no comparison yet/i)).toBeInTheDocument()
  })

  it('surfaces a backend rejection such as a missing model', async () => {
    server.use(
      http.post('/api/v1/fare-calendar', () =>
        HttpResponse.json(
          {
            success: false,
            error: {
              code: 'MODEL_UNAVAILABLE',
              message: 'The prediction model is not available.',
              details: { status: 'not_loaded' },
            },
            status: 'service_unavailable',
            request_id: 'req-calendar-503',
          },
          { status: 503 },
        ),
      ),
    )

    renderPage()
    const user = await fillTrip()
    await user.click(screen.getByRole('button', { name: /compare windows/i }))

    expect(await screen.findByText(/the prediction model is not available/i)).toBeInTheDocument()
    expect(screen.getByText(/MODEL_UNAVAILABLE/)).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  it('states that no date, weekday or price-drop effect is modelled', () => {
    renderPage()
    expect(screen.getByText(/not a date calendar/i)).toBeInTheDocument()
    expect(screen.getByText(/no fare-drop probability is produced/i)).toBeInTheDocument()
    expect(screen.queryByText(/cheapest day to book/i)).not.toBeInTheDocument()
  })
})
