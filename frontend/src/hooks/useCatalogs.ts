import { api } from '../lib/api/endpoints'
import type { CabinItem, RouteItem, StopsResponse } from '../lib/api/types'
import { useAsync } from './useAsync'

export interface Catalogs {
  airlines: string[]
  routes: RouteItem[]
  cabins: CabinItem[]
  stops: StopsResponse['stops']
  stopsNote: string | null
  /** Sorted, de-duplicated city list derived from the directional routes. */
  cities: string[]
}

const EMPTY: Catalogs = {
  airlines: [],
  routes: [],
  cabins: [],
  stops: [],
  stopsNote: null,
  cities: [],
}

/**
 * Loads every catalog the form needs from the backend, in parallel.
 *
 * Catalogs are model-derived (feature_schema.json), so nothing here is hardcoded: a retrained model
 * changes the dropdowns without touching the frontend.
 */
export function useCatalogs() {
  const state = useAsync<Catalogs>(async (signal) => {
    const [airlines, routes, cabins, stops] = await Promise.all([
      api.airlines({ signal }),
      api.routes(undefined, { signal }),
      api.cabins({ signal }),
      api.stops({ signal }),
    ])

    const cities = Array.from(
      new Set(routes.routes.flatMap((route) => [route.source_city, route.destination_city])),
    ).sort((a, b) => a.localeCompare(b))

    return {
      airlines: airlines.airlines,
      routes: routes.routes,
      cabins: cabins.cabins,
      stops: stops.stops,
      stopsNote: stops.note,
      cities,
    }
  }, [])

  return { ...state, data: state.data ?? EMPTY }
}
