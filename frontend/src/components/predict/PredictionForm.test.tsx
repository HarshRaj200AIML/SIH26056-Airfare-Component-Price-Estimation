import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it, vi } from 'vitest'

import type { Catalogs } from '../../hooks/useCatalogs'
import { errorEnvelope } from '../../tests/fixtures'
import { server } from '../../tests/server'
import { PredictionForm } from './PredictionForm'

const catalogs: Catalogs = {
  airlines: ['Air India', 'AirAsia', 'Go First', 'IndiGo', 'SpiceJet', 'Vistara'],
  routes: [
    { route_id: 'Delhi-Mumbai', source_city: 'Delhi', destination_city: 'Mumbai' },
    { route_id: 'Mumbai-Delhi', source_city: 'Mumbai', destination_city: 'Delhi' },
  ],
  cabins: [
    { cabin: 'Business', interval_half_width_inr: 9971.65, measured_coverage_pct: 78.39 },
    { cabin: 'Economy', interval_half_width_inr: 1871.15, measured_coverage_pct: 83.42 },
  ],
  stops: ['zero', 'one', 'two_or_more'],
  stopsNote: 'Stop categories are the labels accepted by the Phase 3 inference contract.',
  cities: ['Delhi', 'Mumbai'],
}

async function fillValidTrip(overrides: { daysLeft?: string; destination?: string } = {}) {
  const user = userEvent.setup()
  await user.selectOptions(screen.getByLabelText(/^airline/i), 'IndiGo')
  await user.selectOptions(screen.getByLabelText(/cabin class/i), 'Economy')
  await user.selectOptions(screen.getByLabelText(/origin city/i), 'Delhi')
  await user.selectOptions(
    screen.getByLabelText(/destination city/i),
    overrides.destination ?? 'Mumbai',
  )
  await user.type(screen.getByLabelText(/duration \(hours\)/i), '2.17')
  await user.selectOptions(screen.getByLabelText(/^stops/i), 'zero')
  await user.type(
    screen.getByLabelText(/days left before departure/i),
    overrides.daysLeft ?? '15',
  )
  return user
}

describe('PredictionForm', () => {
  it('blocks submission until required fields are provided', async () => {
    const onSuccess = vi.fn()
    render(<PredictionForm catalogs={catalogs} onSuccess={onSuccess} />)
    const user = userEvent.setup()

    await user.click(screen.getByRole('button', { name: /estimate fare/i }))

    expect(await screen.findByText('Select an airline.')).toBeInTheDocument()
    expect(screen.getByText('Select an origin city.')).toBeInTheDocument()
    expect(screen.getByText('Select a destination city.')).toBeInTheDocument()
    expect(screen.getByLabelText(/duration \(hours\)/i)).toHaveAttribute('aria-invalid', 'true')
    expect(onSuccess).not.toHaveBeenCalled()
  })

  it('rejects identical origin and destination', async () => {
    const onSuccess = vi.fn()
    render(<PredictionForm catalogs={catalogs} onSuccess={onSuccess} />)
    const user = await fillValidTrip({ destination: 'Delhi' })

    await user.click(screen.getByRole('button', { name: /estimate fare/i }))

    expect(
      await screen.findByText('Destination must differ from the origin city.'),
    ).toBeInTheDocument()
    expect(onSuccess).not.toHaveBeenCalled()
  })

  it('enforces the trained booking window (1–49 days)', async () => {
    const onSuccess = vi.fn()
    render(<PredictionForm catalogs={catalogs} onSuccess={onSuccess} />)
    const user = await fillValidTrip({ daysLeft: '60' })

    await user.click(screen.getByRole('button', { name: /estimate fare/i }))

    expect(
      await screen.findByText(/trained on 1–49 days before departure/i),
    ).toBeInTheDocument()
    expect(onSuccess).not.toHaveBeenCalled()
  })

  it('submits the API payload and reports the result', async () => {
    const onSuccess = vi.fn()
    let captured: unknown = null
    server.use(
      http.post('/api/v1/predict', async ({ request }) => {
        captured = await request.json()
        const { predictionResponse } = await import('../../tests/fixtures')
        return HttpResponse.json(predictionResponse)
      }),
    )

    render(<PredictionForm catalogs={catalogs} onSuccess={onSuccess} />)
    const user = await fillValidTrip()
    await user.click(screen.getByRole('button', { name: /estimate fare/i }))

    await waitFor(() => expect(onSuccess).toHaveBeenCalledTimes(1))

    expect(captured).toMatchObject({
      airline: 'IndiGo',
      cabin: 'Economy',
      source_city: 'Delhi',
      destination_city: 'Mumbai',
      stops: 'zero',
      days_left: 15,
      duration: 2.17,
    })
    // Optional timing is omitted so the API applies and reports its own defaults.
    expect(captured).not.toHaveProperty('departure_slot')
    expect(onSuccess.mock.calls[0]?.[1]).toMatchObject({
      prediction: { estimated_fare: 3390.58 },
    })
  })

  it('shows the server error and keeps the form editable', async () => {
    server.use(
      http.post('/api/v1/predict', () => HttpResponse.json(errorEnvelope, { status: 422 })),
    )
    const onSuccess = vi.fn()
    render(<PredictionForm catalogs={catalogs} onSuccess={onSuccess} />)
    const user = await fillValidTrip()

    await user.click(screen.getByRole('button', { name: /estimate fare/i }))

    expect(
      (await screen.findAllByText("airline='Emirates' is not a category the model was trained on"))
        .length,
    ).toBeGreaterThan(0)
    expect(screen.getByText(/UNKNOWN_CATEGORY/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /estimate fare/i })).toBeEnabled()
    expect(onSuccess).not.toHaveBeenCalled()
  })

  it('attaches schema-level errors (details.fields[]) to the offending input', async () => {
    // The backend reports model-level failures as details.field and schema-level failures as
    // details.fields[]; both must land on the input, not only in the banner.
    server.use(
      http.post('/api/v1/predict', () =>
        HttpResponse.json(
          {
            success: false,
            error: {
              code: 'VALIDATION_ERROR',
              message: 'The request payload failed schema validation.',
              details: {
                fields: [
                  {
                    field: 'days_left',
                    message: 'Value error, days_left must be at most 49',
                    type: 'value_error',
                  },
                ],
              },
            },
            status: 'validation_error',
            request_id: 'req-schema-shape',
          },
          { status: 422 },
        ),
      ),
    )
    render(<PredictionForm catalogs={catalogs} onSuccess={vi.fn()} />)
    const user = await fillValidTrip()

    await user.click(screen.getByRole('button', { name: /estimate fare/i }))

    expect(
      (await screen.findAllByText(/days_left must be at most 49/i)).length,
    ).toBeGreaterThan(0)
    expect(screen.getByLabelText(/days left before departure/i)).toHaveAttribute(
      'aria-invalid',
      'true',
    )
  })

  it('rejects a 200 response that does not match the contract', async () => {
    server.use(
      http.post('/api/v1/predict', () =>
        HttpResponse.json({ prediction: null }, { status: 200 }),
      ),
    )
    const onSuccess = vi.fn()
    render(<PredictionForm catalogs={catalogs} onSuccess={onSuccess} />)
    const user = await fillValidTrip()

    await user.click(screen.getByRole('button', { name: /estimate fare/i }))

    expect(await screen.findByText(/unexpected response/i)).toBeInTheDocument()
    expect(onSuccess).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: /estimate fare/i })).toBeEnabled()
  })

  it('exposes an accessible label for every control', () => {
    render(<PredictionForm catalogs={catalogs} onSuccess={vi.fn()} />)
    for (const label of [
      /^airline/i,
      /cabin class/i,
      /origin city/i,
      /destination city/i,
      /duration \(hours\)/i,
      /^stops/i,
      /days left before departure/i,
    ]) {
      expect(screen.getByLabelText(label)).toBeInTheDocument()
    }
  })

  it('does not offer any date picker, because the model has no date input', () => {
    render(<PredictionForm catalogs={catalogs} onSuccess={vi.fn()} />)
    expect(document.querySelector('input[type="date"]')).toBeNull()
    expect(screen.queryByLabelText(/departure date/i)).not.toBeInTheDocument()
  })
})
