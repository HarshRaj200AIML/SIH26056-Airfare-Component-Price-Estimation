import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import DataIntelligencePage from './DataIntelligencePage'

function file() {
  return new File(
    [
      'source_provider,source_reference,origin,destination,airline,cabin_class,observed_fare,currency,observation_timestamp_utc\n',
      'csv_upload,REF-1,Delhi,Mumbai,IndiGo,Economy,4280,INR,2026-11-01T06:00:00Z\n',
    ],
    'observations.csv',
    { type: 'text/csv' },
  )
}

describe('DataIntelligencePage', () => {
  it('states plainly that live provider data is unavailable', async () => {
    render(<DataIntelligencePage />)

    expect(await screen.findByText(/live fare data is unavailable/i)).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: /fare observation data/i })).toBeInTheDocument()
    expect(await screen.findByText(/no authorized live fare provider is configured/i)).toBeInTheDocument()
    expect(screen.getAllByText(/imported historical record/i).length).toBeGreaterThan(0)
  })

  it('previews a file and reports accepted, rejected and stored counts', async () => {
    const user = userEvent.setup()
    render(<DataIntelligencePage />)

    await user.upload(screen.getByLabelText(/observation file/i), file())
    await user.click(screen.getByRole('button', { name: /validate/i }))

    expect(await screen.findByText(/preview only/i)).toBeInTheDocument()
    expect(screen.getByText('Rejected')).toBeInTheDocument()
    expect(screen.getByText('INVALID_CURRENCY')).toBeInTheDocument()
    // A preview never claims to have stored anything.
    expect(screen.getByText(/nothing stored/i)).toBeInTheDocument()
  })

  it('imports the accepted rows and confirms what was stored', async () => {
    const user = userEvent.setup()
    render(<DataIntelligencePage />)

    await user.upload(screen.getByLabelText(/observation file/i), file())
    await user.click(screen.getByRole('button', { name: /import accepted rows/i }))

    expect(await screen.findByText(/import complete/i)).toBeInTheDocument()
    await waitFor(() => expect(screen.getByText(/3 row\(s\) stored/i)).toBeInTheDocument())
  })

  it('labels stored observations as historical records, not live fares', async () => {
    render(<DataIntelligencePage />)

    expect(await screen.findByText('Delhi → Mumbai')).toBeInTheDocument()
    expect(screen.queryByText(/^live fare$/i)).not.toBeInTheDocument()
    expect(screen.getAllByText(/imported historical record · not a live fare/i).length).toBeGreaterThan(0)
  })
})
