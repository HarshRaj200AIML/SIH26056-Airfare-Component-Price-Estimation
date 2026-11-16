import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import ModelPage from './ModelPage'

describe('ModelPage', () => {
  it('renders the real metrics returned by /model-info', async () => {
    render(
      <MemoryRouter>
        <ModelPage />
      </MemoryRouter>,
    )

    expect(await screen.findByRole('heading', { name: 'Random Forest' })).toBeInTheDocument()
    // ₹ formatting of MAE 2613.2787 on the test split.
    expect(screen.getAllByText('₹2,613').length).toBeGreaterThan(0)
    expect(screen.getAllByText('₹4,739').length).toBeGreaterThan(0)
    expect(screen.getByText('0.9531')).toBeInTheDocument()
    expect(screen.getByText('3,00,153')).toBeInTheDocument()
    expect(screen.getByText(/phase3-v1.0.0/)).toBeInTheDocument()
  })

  it('lists the documented limitations and known weaknesses without softening them', async () => {
    render(
      <MemoryRouter>
        <ModelPage />
      </MemoryRouter>,
    )

    expect(await screen.findByText(/no departure date in the source corpus/i)).toBeInTheDocument()
    expect(screen.getByText(/Hyderabad-Bangalore: test MAE 10,503.19 INR/i)).toBeInTheDocument()
    expect(screen.getByText(/Business cabin bias \+956.84 INR/i)).toBeInTheDocument()
  })

  it('shows the per-cabin conformal widths', async () => {
    render(
      <MemoryRouter>
        <ModelPage />
      </MemoryRouter>,
    )

    expect(await screen.findByText('±₹9,972')).toBeInTheDocument()
    expect(screen.getByText('±₹1,871')).toBeInTheDocument()
  })
})
