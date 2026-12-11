import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import ModelResearchPage from './ModelResearchPage'

describe('ModelResearchPage', () => {
  it('states that the research candidate is experimental and Phase 3 remains active', async () => {
    render(<ModelResearchPage />)

    expect(await screen.findByRole('heading', { name: /^model research$/i })).toBeInTheDocument()
    expect(
      await screen.findByText(/phase 3 random forest remains the active model/i),
    ).toBeInTheDocument()
    expect(screen.getByText(/experimental · experimental not active/i)).toBeInTheDocument()
    expect(screen.getByText(/promotion: none/i)).toBeInTheDocument()
  })

  it('reports unavailable optional libraries honestly instead of inventing metrics', async () => {
    render(<ModelResearchPage />)

    expect(await screen.findAllByText('NOT AVAILABLE')).toHaveLength(4)
    expect(screen.getByText(/nothing was installed/i)).toBeInTheDocument()
    expect(screen.getByText(/deterministic bounded grid/i)).toBeInTheDocument()
  })

  it('shows the frozen candidate, its baseline comparison and the weak segment', async () => {
    render(<ModelResearchPage />)

    expect((await screen.findAllByText('Random Forest (trees_200)')).length).toBeGreaterThan(0)
    expect(await screen.findByText(/frozen candidate vs phase 3 baseline re-fit/i)).toBeInTheDocument()
    expect(await screen.findByText('Hyderabad-Bangalore')).toBeInTheDocument()
    expect(screen.getByText(/systematically over-predicted/i)).toBeInTheDocument()
  })

  it('keeps the long experiment id breakable so narrow layouts do not overflow', async () => {
    render(<ModelResearchPage />)

    const id = await screen.findByText(/^p24_frozen_/)
    expect(id.tagName).toBe('CODE')
    expect(id.textContent?.length).toBeGreaterThan(30)
    expect(id.closest('p')?.className).toContain('break-all')
    // The id must not sit in a card description, where an unbreakable token widens the page.
    const header = screen.getByText(/selection used validation only/i)
    expect(header.textContent).not.toContain('p24_frozen')
  })

  it('describes the single post-freeze test evaluation', async () => {
    render(<ModelResearchPage />)

    expect(await screen.findByText(/test split was read once, after selection was frozen/i)).toBeInTheDocument()
    expect(screen.getByText(/it is not an accuracy percentage/i)).toBeInTheDocument()
  })
})
