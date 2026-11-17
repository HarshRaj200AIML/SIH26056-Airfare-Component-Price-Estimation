import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import { adviceInsufficientResponse, adviceResponse } from '../tests/fixtures'
import { server } from '../tests/server'
import AdvicePage from './AdvicePage'

function renderPage() {
  return render(
    <MemoryRouter>
      <AdvicePage />
    </MemoryRouter>,
  )
}

async function fillTrip() {
  // Catalogs load asynchronously; wait for a real option before selecting.
  await screen.findByRole('option', { name: 'IndiGo' })
  const user = userEvent.setup()
  await user.selectOptions(screen.getByLabelText(/^airline/i), 'IndiGo')
  await user.selectOptions(screen.getByLabelText(/cabin class/i), 'Economy')
  await user.selectOptions(screen.getByLabelText(/origin city/i), 'Delhi')
  await user.selectOptions(screen.getByLabelText(/destination city/i), 'Mumbai')
  await user.type(screen.getByLabelText(/duration \(hours\)/i), '2.17')
  await user.selectOptions(screen.getByLabelText(/^stops/i), 'zero')
  await user.type(screen.getByLabelText(/days left before departure/i), '15')
  return user
}

describe('AdvicePage', () => {
  it('renders a WAIT decision with the exact numbers the API returned', async () => {
    let quotedBody: unknown = null
    server.use(
      http.post('/api/v1/advice', async ({ request }) => {
        quotedBody = await request.json()
        return HttpResponse.json(adviceResponse)
      }),
    )

    renderPage()
    const user = await fillTrip()
    await user.type(screen.getByLabelText(/quoted fare/i), '6500')
    await user.click(screen.getByRole('button', { name: /get advice/i }))

    expect(await screen.findByRole('heading', { name: /^wait/i })).toBeInTheDocument()
    expect(screen.getByText(adviceResponse.rationale)).toBeInTheDocument()
    expect(screen.getByText(/₹1,519.43 – ₹5,261.73/)).toBeInTheDocument()
    expect(screen.getByText(/₹1,238.27 – ₹3,109.42/)).toBeInTheDocument()
    expect(screen.getByText(/not a forecast that the fare will fall/i)).toBeInTheDocument()
    expect(quotedBody).toMatchObject({
      airline: 'IndiGo',
      cabin: 'Economy',
      source_city: 'Delhi',
      destination_city: 'Mumbai',
      stops: 'zero',
      days_left: 15,
      quoted_fare: 6500,
      risk_preference: 'medium',
    })
  })

  it('renders INSUFFICIENT_EVIDENCE when no quote is supplied', async () => {
    server.use(
      http.post('/api/v1/advice', () => HttpResponse.json(adviceInsufficientResponse)),
    )

    renderPage()
    const user = await fillTrip()
    await user.click(screen.getByRole('button', { name: /get advice/i }))

    expect(
      await screen.findByRole('heading', { name: /not enough evidence/i }),
    ).toBeInTheDocument()
    expect(screen.getByText(adviceInsufficientResponse.rationale)).toBeInTheDocument()
    expect(screen.queryByText(/possible overpayment/i)).not.toBeInTheDocument()
  })

  it('rejects a nonsensical quote before calling the API', async () => {
    let called = false
    server.use(
      http.post('/api/v1/advice', () => {
        called = true
        return HttpResponse.json(adviceResponse)
      }),
    )

    renderPage()
    const user = await fillTrip()
    await user.type(screen.getByLabelText(/quoted fare/i), '2000000')
    await user.click(screen.getByRole('button', { name: /get advice/i }))

    expect(await screen.findByText(/at most ₹10,00,000/i)).toBeInTheDocument()
    expect(called).toBe(false)
  })

  it('surfaces a backend rejection without clearing the form', async () => {
    server.use(
      http.post('/api/v1/advice', () =>
        HttpResponse.json(
          {
            success: false,
            error: {
              code: 'UNKNOWN_CATEGORY',
              message: "airline='Emirates' is not a category the model was trained on",
              details: { field: 'airline' },
            },
            status: 'validation_error',
            request_id: 'req-advice-1',
          },
          { status: 422 },
        ),
      ),
    )

    renderPage()
    const user = await fillTrip()
    await user.type(screen.getByLabelText(/quoted fare/i), '6500')
    await user.click(screen.getByRole('button', { name: /get advice/i }))

    expect(await screen.findByText(/not a category the model was trained on/i)).toBeInTheDocument()
    expect(screen.getByText(/UNKNOWN_CATEGORY/)).toBeInTheDocument()
    await waitFor(() =>
      expect(screen.getByRole('button', { name: /get advice/i })).toBeEnabled(),
    )
    expect(screen.getByLabelText(/quoted fare/i)).toHaveValue(6500)
  })

  it('states plainly that the answer is not a price forecast', () => {
    renderPage()
    expect(screen.getByText(/this is not a fare forecast/i)).toBeInTheDocument()
    expect(screen.queryByText(/price will (rise|fall)/i)).not.toBeInTheDocument()
  })
})
