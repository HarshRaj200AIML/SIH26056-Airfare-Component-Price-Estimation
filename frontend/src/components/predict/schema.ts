import { z } from 'zod'

import type { Catalogs } from '../../hooks/useCatalogs'

/** Booking window the Phase 3 model was trained on (`/model-info` → dataset.booking_window). */
export const DAYS_LEFT_MIN = 1
export const DAYS_LEFT_MAX = 49
/** Duration support recorded in the Phase 3 model card; the API schema allows up to 60 h. */
export const DURATION_MIN = 0.83
export const DURATION_MAX = 47.75

export const SLOT_OPTIONS = [
  'Early_Morning',
  'Morning',
  'Afternoon',
  'Evening',
  'Night',
  'Late_Night',
] as const

export const emptyPredictionValues = {
  airline: '',
  source_city: '',
  destination_city: '',
  duration: undefined as number | undefined,
  stops: '',
  days_left: undefined as number | undefined,
  cabin: '',
  departure_slot: '',
  arrival_slot: '',
}

export type PredictionFormValues = z.infer<ReturnType<typeof createPredictionSchema>>

/**
 * Client-side mirror of the API contract. Membership lists come from the backend catalogs, so the
 * form can only offer values the model accepts; the server remains the authority (its 422 responses
 * are surfaced verbatim).
 */
export function createPredictionSchema(catalogs: Pick<Catalogs, 'airlines' | 'cities' | 'cabins' | 'stops'>) {
  const airlineSet = new Set(catalogs.airlines.map((value) => value.toLowerCase()))
  const citySet = new Set(catalogs.cities.map((value) => value.toLowerCase()))
  const cabinSet = new Set(catalogs.cabins.map((item) => item.cabin.toLowerCase()))
  const stopSet = new Set(catalogs.stops.map((value) => value.toLowerCase()))
  const hasCatalogs = catalogs.airlines.length > 0

  return z
    .object({
      airline: z
        .string()
        .min(1, 'Select an airline.')
        .refine(
          (value) => !hasCatalogs || airlineSet.has(value.toLowerCase()),
          'That airline is not part of the trained model.',
        ),
      source_city: z
        .string()
        .min(1, 'Select an origin city.')
        .refine(
          (value) => catalogs.cities.length === 0 || citySet.has(value.toLowerCase()),
          'That city is not part of the trained model.',
        ),
      destination_city: z
        .string()
        .min(1, 'Select a destination city.')
        .refine(
          (value) => catalogs.cities.length === 0 || citySet.has(value.toLowerCase()),
          'That city is not part of the trained model.',
        ),
      // Must agree with the model card: the API accepts up to 60 h, but the trained model has never
      // seen a flight outside 0.83–47.75 h, so anything else is a request it cannot answer.
      duration: z
        .number({ error: 'Enter the scheduled duration in hours.' })
        .min(
          DURATION_MIN,
          `Duration must be at least ${DURATION_MIN} h — the shortest flight in the training data.`,
        )
        .max(
          DURATION_MAX,
          `Duration must be at most ${DURATION_MAX} h — the longest flight the model was trained on.`,
        ),
      stops: z
        .string()
        .min(1, 'Select the stop category.')
        .refine(
          (value) => catalogs.stops.length === 0 || stopSet.has(value.toLowerCase()),
          'That stop category is not supported.',
        ),
      days_left: z
        .number({ error: 'Enter how many days remain before departure.' })
        .int('Use a whole number of days.')
        .min(DAYS_LEFT_MIN, 'Days left must be at least 1.')
        .max(
          DAYS_LEFT_MAX,
          `The model was trained on ${DAYS_LEFT_MIN}–${DAYS_LEFT_MAX} days before departure.`,
        ),
      cabin: z
        .string()
        .min(1, 'Select a cabin class.')
        .refine(
          (value) => catalogs.cabins.length === 0 || cabinSet.has(value.toLowerCase()),
          'That cabin is not supported.',
        ),
      departure_slot: z.string().optional(),
      arrival_slot: z.string().optional(),
    })
    .superRefine((values, context) => {
      if (
        values.source_city &&
        values.destination_city &&
        values.source_city.trim().toLowerCase() === values.destination_city.trim().toLowerCase()
      ) {
        context.addIssue({
          code: 'custom',
          path: ['destination_city'],
          message: 'Destination must differ from the origin city.',
        })
      }
    })
}
