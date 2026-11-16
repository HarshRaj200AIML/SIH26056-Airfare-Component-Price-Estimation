import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { ErrorBoundary } from './ErrorBoundary'

function Exploding({ explode }: { explode: boolean }) {
  if (explode) throw new Error('simulated render failure')
  return <p>recovered content</p>
}

describe('ErrorBoundary', () => {
  it('shows a recoverable screen instead of a blank page', () => {
    const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {})
    render(
      <ErrorBoundary>
        <Exploding explode />
      </ErrorBoundary>,
    )

    expect(screen.getByRole('heading', { name: /could not be displayed/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /try again/i })).toBeInTheDocument()
    expect(consoleSpy).toHaveBeenCalled()
  })

  it('renders children normally when nothing throws', () => {
    render(
      <ErrorBoundary>
        <Exploding explode={false} />
      </ErrorBoundary>,
    )
    expect(screen.getByText('recovered content')).toBeInTheDocument()
  })

  it('recovers when the retry succeeds', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    let shouldThrow = true
    function Flaky() {
      if (shouldThrow) throw new Error('simulated render failure')
      return <p>recovered content</p>
    }

    render(
      <ErrorBoundary>
        <Flaky />
      </ErrorBoundary>,
    )
    expect(screen.getByRole('heading', { name: /could not be displayed/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /back to overview/i })).toBeInTheDocument()

    shouldThrow = false
    await userEvent.setup().click(screen.getByRole('button', { name: /try again/i }))
    expect(await screen.findByText('recovered content')).toBeInTheDocument()
  })
})
