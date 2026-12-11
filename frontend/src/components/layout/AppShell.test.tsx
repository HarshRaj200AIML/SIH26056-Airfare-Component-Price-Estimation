import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import AppShell from './AppShell'

function renderShell() {
  return render(
    <MemoryRouter initialEntries={['/']}>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<h1>Overview content</h1>} />
        </Route>
      </Routes>
    </MemoryRouter>,
  )
}

describe('AppShell', () => {
  it('provides a skip link, a main landmark and both navigation surfaces', () => {
    renderShell()

    expect(screen.getByRole('link', { name: /skip to content/i })).toHaveAttribute(
      'href',
      '#main-content',
    )
    expect(screen.getByRole('main')).toHaveAttribute('id', 'main-content')

    const nav = screen.getByRole('navigation', { name: /main navigation/i })
    expect(within(nav).getAllByRole('link')).toHaveLength(19)
    expect(within(nav).getByRole('link', { name: /batch prediction/i })).toHaveAttribute(
      'href',
      '/batch',
    )
    expect(within(nav).getByRole('link', { name: /data intelligence/i })).toHaveAttribute(
      'href',
      '/data-intelligence',
    )
    expect(within(nav).getByRole('link', { name: /buy or wait/i })).toHaveAttribute(
      'href',
      '/advice',
    )
    expect(within(nav).getByRole('link', { name: /predict fare/i })).toHaveAttribute(
      'href',
      '/predict',
    )
    expect(within(nav).getByRole('link', { name: /temporal intelligence/i })).toHaveAttribute(
      'href',
      '/temporal-intelligence',
    )
    expect(within(nav).getByRole('link', { name: /fare calendar/i })).toHaveAttribute(
      'href',
      '/fare-calendar',
    )
    expect(within(nav).getByRole('link', { name: /route optimizer/i })).toHaveAttribute(
      'href',
      '/route-optimizer',
    )
    expect(within(nav).getByRole('link', { name: /anomaly intelligence/i })).toHaveAttribute(
      'href',
      '/anomalies',
    )
    expect(within(nav).getByRole('link', { name: /smart alerts/i })).toHaveAttribute(
      'href',
      '/alerts',
    )
    expect(within(nav).getByRole('link', { name: /eco intelligence/i })).toHaveAttribute(
      'href',
      '/eco',
    )
    expect(within(nav).getByRole('link', { name: /model evaluation/i })).toHaveAttribute(
      'href',
      '/model-evaluation',
    )
    expect(within(nav).getByRole('link', { name: /model research/i })).toHaveAttribute(
      'href',
      '/model-research',
    )
  })

  it('uses a drawer below the desktop breakpoint and closes it with Escape', async () => {
    renderShell()
    const user = userEvent.setup()

    const trigger = screen.getByRole('button', { name: /open navigation/i })
    // Class contract: the trigger is mobile-only and the static sidebar is desktop-only.
    expect(trigger.className).toContain('lg:hidden')
    expect(trigger).toHaveAttribute('aria-expanded', 'false')

    await user.click(trigger)

    const dialog = await screen.findByRole('dialog', { name: /navigation/i })
    expect(dialog).toHaveAttribute('aria-modal', 'true')
    expect(trigger).toHaveAttribute('aria-expanded', 'true')

    await user.keyboard('{Escape}')
    expect(screen.queryByRole('dialog', { name: /navigation/i })).not.toBeInTheDocument()
  })

  it('reports live API status from /health', async () => {
    renderShell()
    expect(await screen.findByRole('link', { name: /api online/i })).toHaveAttribute(
      'href',
      '/status',
    )
  })
})
