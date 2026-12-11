import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import { PredictionProvider } from '../context/PredictionContext'
import { predictionResponse } from '../tests/fixtures'
import {
  explanationAnswerResponse,
  explanationAnswerUnsupportedResponse,
  PHASE19_DISCLAIMER,
  predictionExplanationResponse,
} from '../tests/fixturesPhase19'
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

function useExplanationApi() {
  let body: Record<string, unknown> | null = null
  server.use(
    http.post('/api/v1/explanations/predict', async ({ request: httpRequest }) => {
      body = (await httpRequest.json()) as Record<string, unknown>
      return HttpResponse.json(predictionExplanationResponse)
    }),
  )
  return () => body
}

describe('ExplainPage', () => {
  it('requests the Phase 19 explanation and renders the reconciled SHAP values', async () => {
    seed()
    const lastBody = useExplanationApi()

    renderPage()

    expect(await screen.findByText('₹21,047.50')).toBeInTheDocument()
    expect(screen.getAllByText('−₹9,122.73').length).toBeGreaterThan(0)
    expect(screen.getAllByText('−₹2,900.15').length).toBeGreaterThan(0)
    expect(screen.getByText('Class')).toBeInTheDocument()
    expect(screen.getByText(/matches the estimate/i)).toBeInTheDocument()
    // Baseline + displayed contributions + omitted remainder reconstructs the served estimate.
    expect(screen.getAllByText(/−₹1,910\.28/).length).toBeGreaterThan(0)
    expect(lastBody()).toMatchObject({ ...request, top_k: 12 })
  })

  it('shows the deterministic prose, methodology, caveat and exact disclaimer', async () => {
    seed()
    useExplanationApi()

    renderPage()

    expect(await screen.findByText(predictionExplanationResponse.human.summary)).toBeInTheDocument()
    expect(screen.getByText(predictionExplanationResponse.human.strongest_influence)).toBeInTheDocument()
    expect(screen.getByText(predictionExplanationResponse.methodology)).toBeInTheDocument()
    expect(screen.getByText(predictionExplanationResponse.caveat)).toBeInTheDocument()
    expect(screen.getAllByText(/not causal/i).length).toBeGreaterThan(0)
    expect(screen.getByText(PHASE19_DISCLAIMER)).toBeInTheDocument()
  })

  it('shows the empty state when nothing has been predicted', () => {
    renderPage()
    expect(screen.getByText(/nothing to explain yet/i)).toBeInTheDocument()
  })

  it('renders the API error when the explanation fails', async () => {
    seed()
    server.use(
      http.post('/api/v1/explanations/predict', () =>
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

describe('ExplainPage explanation assistant', () => {
  it('answers a supported question from the computed explanation', async () => {
    seed()
    useExplanationApi()
    let askBody: Record<string, unknown> | null = null
    server.use(
      http.post('/api/v1/explanations/ask', async ({ request: httpRequest }) => {
        askBody = (await httpRequest.json()) as Record<string, unknown>
        return HttpResponse.json(explanationAnswerResponse)
      }),
    )

    const user = userEvent.setup()
    renderPage()

    await user.click(await screen.findByRole('button', { name: 'What increased my fare?' }))

    expect(await screen.findByText(explanationAnswerResponse.answer)).toBeInTheDocument()
    expect(screen.getByText('Grounded in this explanation')).toBeInTheDocument()
    expect(screen.getByText('positive:days_left=944.20')).toBeInTheDocument()
    expect(askBody).toMatchObject({
      ...request,
      question: 'What increased my fare?',
      top_k: 10,
    })
  })

  it('refuses an unsupported question instead of inventing a reason', async () => {
    seed()
    useExplanationApi()
    server.use(
      http.post('/api/v1/explanations/ask', () =>
        HttpResponse.json(explanationAnswerUnsupportedResponse),
      ),
    )

    const user = userEvent.setup()
    renderPage()

    await user.type(
      await screen.findByLabelText(/ask about this estimate/i),
      'Will it rain tomorrow in Mumbai?',
    )
    const form = screen.getByRole('button', { name: 'Ask' }).closest('form')
    expect(form).not.toBeNull()
    await user.click(within(form as HTMLElement).getByRole('button', { name: 'Ask' }))

    expect(
      await screen.findByText(explanationAnswerUnsupportedResponse.answer),
    ).toBeInTheDocument()
    expect(screen.getByText('Not answerable from this explanation')).toBeInTheDocument()
  })

  it('shows the assistant error when the question endpoint fails', async () => {
    seed()
    useExplanationApi()
    server.use(
      http.post('/api/v1/explanations/ask', () =>
        HttpResponse.json(
          {
            success: false,
            error: { code: 'MODEL_UNAVAILABLE', message: 'Explanation service unavailable.' },
            request_id: 'req-10',
          },
          { status: 503 },
        ),
      ),
    )

    const user = userEvent.setup()
    renderPage()

    await user.click(await screen.findByRole('button', { name: 'Why this price?' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(/explanation service unavailable/i)
  })
})
