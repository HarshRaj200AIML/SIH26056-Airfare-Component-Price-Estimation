import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import { historyResponse } from '../tests/fixtures'
import { server } from '../tests/server'
import HistoryPage from './HistoryPage'

function renderPage(initialPath = '/history') {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <Routes>
        <Route path="/history" element={<HistoryPage />} />
        <Route path="/history/:id" element={<HistoryPage />} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('HistoryPage', () => {
  it('lists stored predictions with their fare and interval', async () => {
    renderPage()

    expect((await screen.findAllByText('Vistara')).length).toBeGreaterThan(0)
    expect(screen.getAllByText('₹48,100').length).toBeGreaterThan(0)
    expect(screen.getAllByText('₹3,391').length).toBeGreaterThan(0)
    expect(screen.getByText(/1–2 of 2 records/i)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Delhi → Mumbai/i })).toHaveAttribute(
      'href',
      '/history/1',
    )
  })

  it('shows an empty state when the API returns no rows', async () => {
    server.use(
      http.get('/api/v1/predictions', () =>
        HttpResponse.json({ total: 0, limit: 25, offset: 0, items: [] }),
      ),
    )
    renderPage()

    expect(await screen.findByText(/no estimates recorded yet/i)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /create the first estimate/i })).toBeInTheDocument()
  })

  it('explains a 401 instead of showing a blank table', async () => {
    server.use(
      http.get('/api/v1/predictions', () =>
        HttpResponse.json({ detail: 'Invalid or missing API key.' }, { status: 401 }),
      ),
    )
    renderPage()

    expect(await screen.findByRole('alert')).toHaveTextContent(/requires an API key/i)
    expect(screen.getByLabelText(/shared api key/i)).toBeInTheDocument()
  })

  it('surfaces a disabled persistence deployment', async () => {
    server.use(
      http.get('/api/v1/predictions', () =>
        HttpResponse.json(
          {
            success: false,
            error: {
              code: 'DATABASE_UNAVAILABLE',
              message: 'Prediction history is disabled on this deployment.',
            },
            request_id: 'req-1',
          },
          { status: 503 },
        ),
      ),
    )
    renderPage()

    expect(
      await screen.findByText(/prediction history is disabled on this deployment/i),
    ).toBeInTheDocument()
    expect(screen.getByText(/PERSISTENCE_ENABLED=false/i)).toBeInTheDocument()
  })

  it('requests the next page with the offset from the URL', async () => {
    const requested: string[] = []
    server.use(
      http.get('/api/v1/predictions', ({ request }) => {
        const url = new URL(request.url)
        requested.push(url.search)
        return HttpResponse.json({ ...historyResponse, total: 60 })
      }),
    )
    renderPage()

    const user = userEvent.setup()
    const next = await screen.findByRole('button', { name: /next/i })
    await user.click(next)

    await waitFor(() => expect(requested.some((search) => search.includes('offset=25'))).toBe(true))
  })

  it('opens the stored record detail from a deep link', async () => {
    renderPage('/history/2')

    expect(await screen.findByRole('dialog')).toBeInTheDocument()
    expect(screen.getByText('Prediction #2')).toBeInTheDocument()
    expect(screen.getByText('₹48,099.56')).toBeInTheDocument()
    expect(screen.getByText(/only the stored prediction is shown/i)).toBeInTheDocument()
  })

  it('closes the detail drawer with Escape', async () => {
    const user = userEvent.setup()
    renderPage('/history/1')

    expect(await screen.findByRole('dialog')).toBeInTheDocument()
    await user.keyboard('{Escape}')

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('shows an empty record state for a missing id instead of a retry loop', async () => {
    server.use(
      http.get('/api/v1/predictions/999', () =>
        HttpResponse.json(
          {
            success: false,
            error: { code: 'NOT_FOUND', message: 'No prediction with id 999.', details: {} },
            request_id: 'req-404',
          },
          { status: 404 },
        ),
      ),
    )
    renderPage('/history/999')

    expect(await screen.findByText(/prediction #999 is not in history/i)).toBeInTheDocument()
    expect(screen.getByRole('dialog')).toBeInTheDocument()
    // No record was rendered and the pointless retry is gone; the drawer offers a way back instead.
    expect(screen.queryByText(/predicted fare/i)).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /try again/i })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /back to history/i })).toBeInTheDocument()
  })

  it('blames the API address, not a record, when the history endpoint itself 404s', async () => {
    server.use(
      http.get('/api/v1/predictions', () =>
        HttpResponse.json({ detail: 'Not Found' }, { status: 404 }),
      ),
    )
    renderPage()

    expect(await screen.findByRole('alert')).toHaveTextContent(
      /does not expose GET \/api\/v1\/predictions/i,
    )
    expect(screen.queryByText(/that record does not exist/i)).not.toBeInTheDocument()
  })

})
