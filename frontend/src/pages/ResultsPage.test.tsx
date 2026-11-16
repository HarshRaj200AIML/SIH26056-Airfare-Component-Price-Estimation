import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import { PredictionProvider } from '../context/PredictionContext'
import { predictionResponse } from '../tests/fixtures'
import ResultsPage from './ResultsPage'

function seedSession(result = predictionResponse) {
  window.sessionStorage.setItem(
    'sih26056.lastPrediction',
    JSON.stringify({
      request: {
        airline: 'IndiGo',
        source_city: 'Delhi',
        destination_city: 'Mumbai',
        duration: 2.17,
        stops: 'zero',
        days_left: 15,
        cabin: 'Economy',
      },
      result,
      explanation: null,
    }),
  )
}

function renderPage() {
  return render(
    <MemoryRouter>
      <PredictionProvider>
        <ResultsPage />
      </PredictionProvider>
    </MemoryRouter>,
  )
}

describe('ResultsPage', () => {
  it('renders the exact estimate, bounds and model version from the API', () => {
    seedSession()
    renderPage()

    expect(screen.getByText('₹3,390.58')).toBeInTheDocument()
    expect(screen.getByText('₹1,519.43')).toBeInTheDocument()
    expect(screen.getByText('₹5,261.73')).toBeInTheDocument()
    expect(screen.getByText('phase3-v1.0.0')).toBeInTheDocument()
    expect(screen.getAllByText(/Random Forest/).length).toBeGreaterThan(0)
    expect(screen.getByText(/Delhi → Mumbai/)).toBeInTheDocument()
    expect(screen.getAllByText(/IndiGo/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Economy/).length).toBeGreaterThan(0)
  })

  it('repeats the backend disclaimer verbatim and never calls the interval a guarantee', () => {
    seedSession()
    renderPage()

    expect(screen.getByText(predictionResponse.disclaimer)).toBeInTheDocument()
    expect(screen.getByText(/not a fare an airline will honour/i)).toBeInTheDocument()
    expect(screen.queryByText(/guaranteed fare/i)).not.toBeInTheDocument()
  })

  it('shows applied defaults reported by the API', () => {
    seedSession()
    renderPage()
    expect(screen.getByText('DEPARTURE_SLOT_DEFAULTED to Morning')).toBeInTheDocument()
  })

  it('renders an empty state when there is no estimate in the session', () => {
    renderPage()
    expect(screen.getByText(/no estimate in this session/i)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /estimate a fare/i })).toHaveAttribute(
      'href',
      '/predict',
    )
  })

  it('marks an unpersisted prediction instead of implying it was stored', () => {
    seedSession({ ...predictionResponse, persisted: false })
    renderPage()
    expect(screen.getByText(/not stored/i)).toBeInTheDocument()
    expect(
      screen.getByText(/could not write it to prediction history/i),
    ).toBeInTheDocument()
  })
})
