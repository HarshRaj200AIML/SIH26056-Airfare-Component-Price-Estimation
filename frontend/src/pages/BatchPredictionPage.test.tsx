import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import { batchResults, batchUpload } from '../tests/fixturesPhase18'
import { server } from '../tests/server'
import BatchPredictionPage from './BatchPredictionPage'

function renderPage() {
  return render(
    <MemoryRouter>
      <BatchPredictionPage />
    </MemoryRouter>,
  )
}

async function uploadCsv() {
  const user = userEvent.setup()
  renderPage()
  const input = await screen.findByLabelText(/^dataset file$/i)
  await user.upload(
    input,
    new File(
      [
        'airline,source_city,destination_city,duration,stops,days_left,cabin\n' +
          'IndiGo,Delhi,Mumbai,2.17,zero,15,Economy\n',
      ],
      'data.csv',
      { type: 'text/csv' },
    ),
  )
  await user.click(screen.getByRole('button', { name: /upload and validate/i }))
  return user
}

describe('BatchPredictionPage', () => {
  it('walks upload → preview → validation → results with the API data', async () => {
    const user = await uploadCsv()

    expect(await screen.findByRole('heading', { name: /parsed dataset/i })).toBeInTheDocument()
    expect(screen.getByText(/data\.csv/)).toBeInTheDocument()

    const mappingTable = screen.getAllByRole('table')[1] as HTMLElement
    expect(within(mappingTable).getAllByText('source_city').length).toBeGreaterThan(0)
    expect(within(mappingTable).getAllByText('optional')).toHaveLength(2)

    await user.click(screen.getByRole('button', { name: /continue to validation/i }))
    expect(await screen.findByText(/every row passed validation/i)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /run predictions/i }))

    expect(await screen.findByText(/distribution of estimates/i)).toBeInTheDocument()
    // The exact model values are rendered, not a placeholder.
    expect(screen.getAllByText('₹3,390.58').length).toBeGreaterThan(0)
    expect(screen.getAllByText('₹1,519 – ₹5,262').length).toBeGreaterThan(0)
    expect(screen.getByText('phase3-v1.0.0')).toBeInTheDocument()
    expect(screen.getAllByText('Predicted')).toHaveLength(2)

    const resultsTable = screen.getAllByRole('table').at(-1)
    expect(resultsTable).toBeDefined()
    expect(within(resultsTable as HTMLElement).getAllByRole('row')).toHaveLength(3)
  })

  it('applies a corrected column mapping and revalidates', async () => {
    let sent: unknown = null
    server.use(
      http.post('/api/v1/batch-predictions/:jobId/validate', async ({ request }) => {
        sent = await request.json()
        return HttpResponse.json(batchUpload)
      }),
    )

    const user = await uploadCsv()
    await screen.findByRole('heading', { name: /parsed dataset/i })

    await user.selectOptions(screen.getByLabelText('Map airline'), 'source_city')
    await user.click(screen.getByRole('button', { name: /apply mapping/i }))

    const body = () => sent as { mapping?: Record<string, string> } | null
    await waitFor(() => expect(body()?.mapping?.airline).toBe('source_city'))
    expect(body()?.mapping?.cabin).toBe('cabin')
  })

  it('sends the search term and shows the matching total', async () => {
    let requested = ''
    server.use(
      http.get('/api/v1/batch-predictions/:jobId/results', ({ request }) => {
        requested = new URL(request.url).searchParams.get('query') ?? ''
        return HttpResponse.json({
          ...batchResults,
          items: [batchResults.items[0]],
          pagination: { ...batchResults.pagination, total: 1, query: requested },
        })
      }),
    )

    const user = await uploadCsv()
    await user.click(await screen.findByRole('button', { name: /continue to validation/i }))
    await user.click(await screen.findByRole('button', { name: /run predictions/i }))
    await screen.findByText(/distribution of estimates/i)

    await user.type(screen.getByLabelText(/^search$/i), 'Mumbai')
    await user.click(screen.getByRole('button', { name: /^search$/i }))

    expect(await screen.findByText(/matching “Mumbai”/i)).toBeInTheDocument()
    expect(requested).toBe('Mumbai')
  })

  it('shows the server error instead of pretending an upload worked', async () => {
    server.use(
      http.post('/api/v1/batch-predictions/upload', () =>
        HttpResponse.json(
          {
            success: false,
            error: {
              code: 'UNSUPPORTED_FILE_TYPE',
              message: 'Legacy .xls workbooks are not supported.',
              details: {},
            },
            request_id: 'abc123',
          },
          { status: 422 },
        ),
      ),
    )

    const user = userEvent.setup()
    renderPage()
    const input = await screen.findByLabelText(/^dataset file$/i)
    await user.upload(input, new File(['x'], 'data.csv', { type: 'text/csv' }))
    await user.click(screen.getByRole('button', { name: /upload and validate/i }))

    expect(await screen.findByText('Legacy .xls workbooks are not supported.')).toBeInTheDocument()
    expect(screen.getByText(/UNSUPPORTED_FILE_TYPE/)).toBeInTheDocument()
    // Still on the upload screen: no job was invented.
    expect(screen.queryByRole('heading', { name: /parsed dataset/i })).not.toBeInTheDocument()
  })

  it('rejects an unsupported extension before calling the API', async () => {
    renderPage()
    const input = await screen.findByLabelText(/^dataset file$/i)
    // fireEvent bypasses the browser's accept filter so the component's own extension check runs.
    fireEvent.change(input, {
      target: { files: [new File(['x'], 'workbook.xls', { type: 'application/vnd.ms-excel' })] },
    })

    expect(await screen.findByText(/only \.csv and \.xlsx files are accepted/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /upload and validate/i })).toBeDisabled()
    expect(batchUpload.job_id).toHaveLength(32)
  })
})
