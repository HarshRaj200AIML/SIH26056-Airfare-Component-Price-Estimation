import { render, screen } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import { PredictionProvider } from '../context/PredictionContext'
import { explanationResponse, predictionResponse } from '../tests/fixtures'
import { server } from '../tests/server'
import ExplainPage from './ExplainPage'

const request = {
  airline: 'IndiGo',
  source_city: 'Delhi',
  destination_city: 'Mumbai',
  duration: 2.17,
  stops: 'zero',
  days_left: 15,
  cabin: 'Economy',
}

function seed() {
  window.sessionStorage.setItem(
    'sih26056.lastPrediction',
    JSON.stringify({ request, result: predictionResponse, explanation: null }),
  )
}

function renderPage() {
  return render(
    <MemoryRouter>
      <PredictionProvider>
        <ExplainPage />
      </PredictionProvider>
    </MemoryRouter>,
  )
}

describe('ExplainPage', () => {
  it('requests a real explanation and renders the returned SHAP values', async () => {
    seed()
    let body: Record<string, unknown> | null = null
    server.use(
      http.post('/api/v1/predict/explain', async ({ request: httpRequest }) => {
        body = (await httpRequest.json()) as Record<string, unknown>
        return HttpResponse.json(explanationResponse)
      }),
    )

    renderPage()

    expect(await screen.findByText('₹21,047.50')).toBeInTheDocument()
    expect(screen.getAllByText('−₹9,122.73').length).toBeGreaterThan(0)
    expect(screen.getAllByText('−₹2,900.15').length).toBeGreaterThan(0)
    expect(screen.getByText('Class')).toBeInTheDocument()
    expect(screen.getByText(/matches the estimate/i)).toBeInTheDocument()
    expect(body).toMatchObject({ ...request, top_k: 12 })
  })

  it('shows the methodology and causal caveat from the response', async () => {
    seed()
    renderPage()

    expect(await screen.findByText(explanationResponse.methodology)).toBeInTheDocument()
    expect(screen.getByText(explanationResponse.caveat)).toBeInTheDocument()
    expect(screen.getAllByText(/not causal/i).length).toBeGreaterThan(0)
  })

  it('shows the empty state when nothing has been predicted', () => {
    renderPage()
    expect(screen.getByText(/nothing to explain yet/i)).toBeInTheDocument()
  })

  it('renders the API error when the explanation fails', async () => {
    seed()
    server.use(
      http.post('/api/v1/predict/explain', () =>
        HttpResponse.json(
          {
            success: false,
            error: { code: 'MODEL_UNAVAILABLE', message: 'Explanation service unavailable.' },
            request_id: 'req-9',
          },
          { status: 503 },
        ),
      ),
    )

    renderPage()

    expect(await screen.findByRole('alert')).toHaveTextContent(/explanation service unavailable/i)
    // A missing model cannot be fixed by retrying the same request, so the panel points at the
    // artifact instead of looping the user through an identical failure.
    expect(screen.getByRole('alert')).toHaveTextContent(/best_model\.joblib/i)
    expect(screen.queryByRole('button', { name: /try again/i })).not.toBeInTheDocument()
  })
})
