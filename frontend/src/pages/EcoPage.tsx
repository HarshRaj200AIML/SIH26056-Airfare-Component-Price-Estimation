import { Leaf, Scale, Wind } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'

import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { Card, CardHeader } from '../components/ui/Card'
import { SelectField, TextField } from '../components/ui/Field'
import { Skeleton } from '../components/ui/Feedback'
import { PageGrid, PageHeader } from '../components/ui/PageHeader'
import { useCatalogs } from '../hooks/useCatalogs'
import { ApiError } from '../lib/api/client'
import { api } from '../lib/api/endpoints'
import type { EcoCompareResponse, EcoEstimateResponse, EcoMethodology } from '../lib/api/types'
import { formatNumber } from '../lib/format'

function kg(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—'
  return `${value.toFixed(2)} kg`
}

export default function EcoPage() {
  const catalogs = useCatalogs()
  const [source, setSource] = useState('')
  const [destination, setDestination] = useState('')
  const [cabin, setCabin] = useState('Economy')
  const [passengers, setPassengers] = useState('1')
  const [stops, setStops] = useState('0')
  const [estimate, setEstimate] = useState<EcoEstimateResponse | null>(null)
  const [comparison, setComparison] = useState<EcoCompareResponse | null>(null)
  const [methodology, setMethodology] = useState<EcoMethodology | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api.ecoMethodology().then(setMethodology).catch(() => setMethodology(null))
  }, [])

  // Never compare a route with itself: the API rejects source == destination for the whole batch.
  const otherCities = useMemo(
    () => catalogs.data.cities.filter((city) => city !== source && city !== destination).slice(0, 4),
    [catalogs.data.cities, source, destination],
  )

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    setError(null)
    if (!source || !destination) {
      setError(new ApiError({ message: 'Choose an origin and a destination.', code: 'MISSING_INPUT', status: 0 }))
      return
    }
    setBusy(true)
    try {
      const payload = {
        source_city: source,
        destination_city: destination,
        cabin,
        passengers: Number(passengers),
        stops: Number(stops),
      }
      const primary = await api.ecoEstimate(payload)
      setEstimate(primary)
      // The comparison is a secondary view: a failure there must not discard the estimate.
      const compared = await api
        .ecoCompare({
          routes: [
            { source_city: source, destination_city: destination, stops: Number(stops) },
            ...otherCities.map((city) => ({ source_city: source, destination_city: city })),
          ],
          cabin,
          passengers: Number(passengers),
        })
        .catch(() => null)
      setComparison(compared)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : null)
      setEstimate(null)
      setComparison(null)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Phase 15 · Emissions intelligence"
        title="Eco intelligence"
        description="Route-level CO2 and CO2e estimates from documented short-haul factors, with every assumption on the page. An approximation, never a measured emission."
      />

      <PageGrid>
        <Card>
          <CardHeader
            title="Estimate emissions"
            description="Distance is great-circle between city reference points, multiplied by a 1.08 routing uplift."
            icon={<Leaf className="size-4.5" aria-hidden="true" />}
          />
          <div className="card-pad pt-5">
            {catalogs.loading ? (
              <Skeleton className="h-[200px]" />
            ) : (
              <form onSubmit={submit} className="space-y-5">
                {error ? (
                  <Alert tone="danger" title="No estimate produced" live>
                    {error.message}
                  </Alert>
                ) : null}
                <div className="grid gap-4 sm:grid-cols-2">
                  <SelectField
                    label="Origin"
                    required
                    placeholder="Select origin"
                    options={catalogs.data.cities.map((value) => ({ value, label: value }))}
                    value={source}
                    onChange={(event) => setSource(event.target.value)}
                  />
                  <SelectField
                    label="Destination"
                    required
                    placeholder="Select destination"
                    options={catalogs.data.cities.map((value) => ({ value, label: value }))}
                    value={destination}
                    onChange={(event) => setDestination(event.target.value)}
                  />
                  <SelectField
                    label="Cabin"
                    options={catalogs.data.cabins.map((item) => ({ value: item.cabin, label: item.cabin }))}
                    value={cabin}
                    onChange={(event) => setCabin(event.target.value)}
                  />
                  <TextField
                    label="Passengers"
                    type="number"
                    min={1}
                    max={9}
                    value={passengers}
                    onChange={(event) => setPassengers(event.target.value)}
                  />
                  <SelectField
                    label="Stops"
                    options={[
                      { value: '0', label: 'Non-stop' },
                      { value: '1', label: '1 stop' },
                      { value: '2', label: '2 stops' },
                    ]}
                    value={stops}
                    onChange={(event) => setStops(event.target.value)}
                    hint="Each stop adds 7 % for an extra take-off/climb cycle (project assumption)."
                  />
                </div>
                <div className="flex justify-end border-t border-line pt-5">
                  <Button type="submit" loading={busy}>
                    {busy ? 'Calculating…' : 'Estimate emissions'}
                  </Button>
                </div>
              </form>
            )}
          </div>
        </Card>

        <aside className="space-y-4">
          {estimate ? (
            <Card className="card-pad" role="status">
              <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
                Estimated emissions
              </p>
              <p className="tnum mt-1 text-2xl font-semibold text-ink-900">
                {kg(estimate.co2e_kg_per_passenger)}
              </p>
              <p className="text-[11px] text-ink-500">CO2e per passenger, radiative forcing included</p>
              <dl className="mt-3 grid grid-cols-2 gap-3 text-[12px]">
                <div>
                  <dt className="text-ink-500">CO2 only</dt>
                  <dd className="tnum font-medium text-ink-900">{kg(estimate.co2_kg_per_passenger)}</dd>
                </div>
                <div>
                  <dt className="text-ink-500">Distance</dt>
                  <dd className="tnum font-medium text-ink-900">
                    {formatNumber(estimate.distance_km)} km
                  </dd>
                </div>
                <div>
                  <dt className="text-ink-500">CO2e total ({estimate.passengers} pax)</dt>
                  <dd className="tnum font-medium text-ink-900">{kg(estimate.co2e_kg_total)}</dd>
                </div>
                <div>
                  <dt className="text-ink-500">Intensity</dt>
                  <dd className="tnum font-medium text-ink-900">
                    {estimate.grams_co2e_per_passenger_km.toFixed(1)} g/pkm
                  </dd>
                </div>
              </dl>
              <p className="mt-3 font-mono text-[11px] text-ink-400">
                {estimate.methodology_version} · {estimate.factor_source} ({estimate.factor_version}) ·
                cabin ×{estimate.cabin_multiplier} · {estimate.data_quality}
              </p>
            </Card>
          ) : (
            <Card className="card-pad">
              <h2 className="flex items-center gap-2 text-sm font-semibold text-ink-900">
                <Scale className="size-4 text-brand-600" aria-hidden="true" />
                What is computed
              </h2>
              <p className="mt-2 text-[13px] leading-relaxed text-ink-500">
                distance × passengers × cabin multiplier × (1 + 0.07 × stops) × a documented
                short-haul factor, reported separately for CO2 and CO2e.
              </p>
            </Card>
          )}
          <Alert tone="info" title="Not a measured emission">
            CO2e includes non-CO2 climate effects through a multiplier; it is not additional CO2. This
            figure is not comparable with a certified calculator or an airline report.
          </Alert>
        </aside>
      </PageGrid>

      {comparison ? (
        <Card>
          <CardHeader
            title="Route comparison"
            description={comparison.lowest_note}
            icon={<Wind className="size-4.5" aria-hidden="true" />}
          />
          <div className="card-pad pt-4">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[520px] text-left text-[12px]">
                <thead className="text-ink-500">
                  <tr className="border-b border-line">
                    <th className="py-2 pr-3 font-medium">#</th>
                    <th className="py-2 pr-3 font-medium">Route</th>
                    <th className="py-2 pr-3 font-medium">Distance</th>
                    <th className="py-2 pr-3 font-medium">CO2e / passenger</th>
                    <th className="py-2 pr-3 font-medium">CO2 / passenger</th>
                    <th className="py-2 font-medium">vs lowest</th>
                  </tr>
                </thead>
                <tbody>
                  {comparison.rows.map((row) => (
                    <tr key={`${row.source_city}-${row.destination_city}`} className="border-b border-line/60">
                      <td className="py-2 pr-3 text-ink-500">{row.rank}</td>
                      <td className="py-2 pr-3 text-ink-900">
                        {row.source_city} → {row.destination_city}
                      </td>
                      <td className="tnum py-2 pr-3 text-ink-700">{formatNumber(row.distance_km)} km</td>
                      <td className="tnum py-2 pr-3 text-ink-900">{kg(row.co2e_kg_per_passenger)}</td>
                      <td className="tnum py-2 pr-3 text-ink-700">{kg(row.co2_kg_per_passenger)}</td>
                      <td className="tnum py-2 text-ink-500">
                        {row.rank === 1
                          ? '—'
                          : `+${row.difference_vs_lowest_kg.toFixed(2)} kg (${row.difference_vs_lowest_pct?.toFixed(1)}%)`}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </Card>
      ) : null}

      {methodology ? (
        <Card>
          <CardHeader title="Methodology and assumptions" description={methodology.formula} />
          <div className="card-pad grid gap-5 pt-4 lg:grid-cols-2">
            <div>
              <h3 className="text-[12px] font-semibold tracking-wide text-ink-600 uppercase">
                Factors
              </h3>
              <ul className="mt-2 space-y-1 text-[12px] text-ink-600">
                <li>CO2: {methodology.co2_factor_kg_per_pkm} kg/pkm (short-haul economy)</li>
                <li>CO2e: {methodology.co2e_factor_kg_per_pkm} kg/pkm (with radiative forcing)</li>
                <li>
                  Cabin multipliers:{' '}
                  {Object.entries(methodology.cabin_multipliers)
                    .map(([key, value]) => `${key} ×${value}`)
                    .join(' · ')}
                </li>
                <li>
                  Distance uplift ×{methodology.distance_uplift_factor} · per stop +
                  {Math.round(methodology.per_stop_uplift * 100)}%
                </li>
                <li>
                  {methodology.factor_source} ({methodology.factor_version}) ·{' '}
                  {methodology.methodology_version}
                </li>
              </ul>
              <p className="mt-3 text-[12px] leading-relaxed text-ink-500">
                {methodology.co2_vs_co2e}
              </p>
            </div>
            <div>
              <h3 className="text-[12px] font-semibold tracking-wide text-ink-600 uppercase">
                Assumptions
              </h3>
              <ul className="mt-2 space-y-2 text-[12px] leading-relaxed text-ink-500">
                {methodology.assumptions.map((item) => (
                  <li key={item.topic}>
                    <span className="font-medium text-ink-700">{item.topic}:</span> {item.statement}
                  </li>
                ))}
              </ul>
            </div>
            <div className="lg:col-span-2">
              <h3 className="text-[12px] font-semibold tracking-wide text-ink-600 uppercase">
                Limitations
              </h3>
              <ul className="mt-2 space-y-1 text-[12px] leading-relaxed text-ink-500">
                {methodology.limitations.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          </div>
        </Card>
      ) : null}
    </div>
  )
}
