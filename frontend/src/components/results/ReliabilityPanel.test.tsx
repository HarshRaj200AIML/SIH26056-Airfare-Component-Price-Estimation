import { render, screen } from '@testing-library/react'

import { phase25Assessment } from '../../tests/fixturesPhase25'
import { ReliabilityPanel } from './ReliabilityPanel'

describe('ReliabilityPanel', () => {
  it('renders the category, interval and evidence for a prediction', () => {
    render(<ReliabilityPanel assessment={phase25Assessment} />)

    expect(screen.getByText('Reliability of this estimate')).toBeInTheDocument()
    expect(screen.getAllByText('low').length).toBeGreaterThan(0)
    expect(screen.getByText(/33,000/)).toBeInTheDocument()
    expect(screen.getByText(/52,940/)).toBeInTheDocument()
    expect(screen.getByText(/measured coverage/i)).toBeInTheDocument()
    expect(screen.getByText(/Hyderabad-Bangalore\|IndiGo\|Business/)).toBeInTheDocument()
    expect(screen.getByText(/n = 360/)).toBeInTheDocument()
    expect(screen.getByText(/phase25-v1\.0\.0/)).toBeInTheDocument()
  })

  it('states that the category is not a probability', () => {
    render(<ReliabilityPanel assessment={phase25Assessment} />)
    expect(screen.getByText(/A category, not a probability/i)).toBeInTheDocument()
    expect(screen.queryByText(/probability of/i)).not.toBeInTheDocument()
  })

  it('lists the exact dimensions that triggered an input warning', () => {
    render(
      <ReliabilityPanel
        assessment={{
          ...phase25Assessment,
          ood: {
            flag_count: 1,
            highest_severity: 'medium',
            by_kind: { invalid: 0, unseen: 0, rare: 1, unusual: 0 },
            is_ood: true,
            flags: [
              {
                dimension: 'route_airline',
                value: 'IndiGo|Delhi-Chennai',
                kind: 'rare',
                severity: 'medium',
                explanation: 'IndiGo on Delhi-Chennai has only 12 training rows (threshold 30)',
                reference: { training_rows: 12 },
              },
            ],
          },
        }}
      />,
    )

    expect(screen.getByText(/Input warnings/i)).toBeInTheDocument()
    expect(screen.getByText(/only 12 training rows/)).toBeInTheDocument()
  })

  it('discloses a weak route beside a more favourable slice', () => {
    render(
      <ReliabilityPanel
        assessment={{
          ...phase25Assessment,
          reliability_category: 'HIGH',
          route_context: {
            route: 'Hyderabad-Bangalore',
            n: 1450,
            mae: 10503.1901,
            bias: 10170.1763,
            category: 'LOW',
            weak: true,
          },
        }}
      />,
    )

    expect(screen.getByText(/Route-level evidence is weak/i)).toBeInTheDocument()
    expect(screen.getByText(/10,503/)).toBeInTheDocument()
    expect(screen.getByText(/1,450/)).toBeInTheDocument()
  })

  it('says so when no validated interval exists instead of inventing one', () => {
    render(
      <ReliabilityPanel
        assessment={{
          ...phase25Assessment,
          prediction_interval: null,
          calibration_status: 'unavailable',
        }}
      />,
    )

    expect(screen.getByText(/No validated interval is available/i)).toBeInTheDocument()
  })
})
