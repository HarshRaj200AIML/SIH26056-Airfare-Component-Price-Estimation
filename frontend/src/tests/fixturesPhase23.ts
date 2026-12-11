/**
 * Recorded-shape payloads for the Phase 23 data-intelligence page.
 *
 * These are test doubles for the network layer only. They describe one preview and one import of a
 * small file; the application never ships observations of its own.
 */
import type {
  DataProvidersResponse,
  DataQualitySummary,
  FareHistory,
  FareObservations,
  IngestionImport,
  IngestionJob,
  IngestionJobs,
  IngestionPreview,
} from '../lib/api/types'

const counts = {
  total_rows: 4,
  blank_rows: 0,
  accepted_rows: 2,
  warning_rows: 1,
  rejected_rows: 1,
  duplicate_rows: 0,
  inserted_rows: 0,
  error_counts: { INVALID_CURRENCY: 1 },
}

const job: IngestionJob = {
  job_id: '6f1c2f8a-1111-4444-8888-1234567890ab',
  status: 'preview',
  provider: 'csv_upload',
  provider_kind: 'file_upload',
  filename: 'observations.csv',
  file_format: 'csv',
  size_bytes: 640,
  counts,
  attempt_count: 1,
  error_message: null,
  created_at: '2026-11-28T09:15:00Z',
  completed_at: null,
}

export const phase23Providers: DataProvidersResponse = {
  providers: [
    {
      provider_id: 'csv_upload',
      label: 'CSV file upload',
      kind: 'file_upload',
      available: true,
      configured: true,
      reason: 'Available. Reads the file you upload; the bytes are parsed in memory.',
      required_credentials: [],
      live_data: false,
    },
    {
      provider_id: 'xlsx_upload',
      label: 'XLSX workbook upload',
      kind: 'file_upload',
      available: true,
      configured: true,
      reason: 'Available. Reads the file you upload; the bytes are parsed in memory.',
      required_credentials: [],
      live_data: false,
    },
    {
      provider_id: 'authorized_api',
      label: 'Authorized provider API',
      kind: 'authorized_api',
      available: false,
      configured: false,
      reason: 'No authorized live fare provider is configured.',
      required_credentials: [
        'FARE_PROVIDER_NAME',
        'FARE_PROVIDER_API_ENDPOINT',
        'FARE_PROVIDER_API_KEY',
      ],
      live_data: false,
    },
  ],
  live_data_available: false,
  file_import_available: true,
  message:
    'Live provider data is unavailable: no authorized fare provider is configured. Only uploaded files can add observations on this deployment.',
  disclaimer:
    'Imported historical fare records with their source provenance. They are observations, not live prices.',
}

export const phase23Quality: DataQualitySummary = {
  observations: {
    total_observations: 3,
    by_status: { accepted: 2, warning: 1 },
    by_provider: { csv_upload: 3 },
    by_cabin: { Economy: 2, Business: 1 },
    route_count: 2,
    airline_count: 2,
    latest_observed_at: '2026-11-02T09:00:00Z',
    earliest_observed_at: '2026-11-01T06:00:00Z',
  },
  ingestion: {
    jobs_total: 2,
    jobs_considered: 2,
    rejected_by_code: { INVALID_CURRENCY: 1 },
    warnings_by_code: { UNSUPPORTED_AIRLINE: 1 },
  },
  checks: [
    { code: 'DUPLICATE_OBSERVATION', label: 'Duplicate observation', severity: 'rejected' },
    { code: 'OUTLIER_FARE', label: 'Fare outlier within its route/cabin group', severity: 'warning' },
    { code: 'IMPOSSIBLE_ORDERING', label: 'Impossible departure/booking ordering', severity: 'rejected' },
  ],
  data_classification: 'imported_historical',
  disclaimer: 'Imported historical fare records with their source provenance.',
}

export const phase23Jobs: IngestionJobs = {
  total: 2,
  limit: 10,
  offset: 0,
  items: [
    { ...job, status: 'completed_with_rejections', counts: { ...counts, inserted_rows: 3 } },
    job,
  ],
}

export const phase23Preview: IngestionPreview = {
  job,
  preview_only: true,
  inserted_rows: 0,
  attempt_count: 1,
  filename: 'observations.csv',
  file_format: 'csv',
  size_bytes: 640,
  encoding: 'utf-8',
  sheet_name: null,
  columns: [
    'source_provider',
    'source_reference',
    'origin',
    'destination',
    'airline',
    'cabin_class',
    'observed_fare',
    'currency',
    'observation_timestamp_utc',
  ],
  mapping: {
    mapping: { origin: 'origin', destination: 'destination', observed_fare: 'observed_fare' },
    detected: ['origin', 'destination', 'airline', 'cabin_class', 'observed_fare', 'currency'],
    missing: [],
    extra: [],
    conversions: [],
    warnings: [],
  },
  preview: [
    {
      row_number: 1,
      source_row: 2,
      source_provider: 'csv_upload',
      source_reference: 'REF-1',
      origin: 'Delhi',
      destination: 'Mumbai',
      airline: 'IndiGo',
      cabin_class: 'Economy',
      observed_fare: 4280,
      currency: 'INR',
      observation_timestamp_utc: '2026-11-01T06:00:00Z',
      departure_datetime_utc: '2026-11-20T03:30:00Z',
      quality_status: 'accepted',
      issue_count: 0,
    },
  ],
  preview_truncated: true,
  validation: counts,
  issues: [
    {
      row_number: 4,
      source_row: 5,
      severity: 'rejected',
      code: 'INVALID_CURRENCY',
      field: 'currency',
      message: 'currency=XXX is not a supported ISO-4217 code.',
    },
  ],
  issues_truncated: false,
  file_warnings: [],
  catalogue_checks_available: true,
  data_classification: 'imported_historical',
  disclaimer: 'Imported historical fare records with their source provenance.',
}

export const phase23Import: IngestionImport = {
  job: {
    ...job,
    status: 'completed_with_rejections',
    counts: { ...counts, inserted_rows: 3 },
    completed_at: '2026-11-28T09:16:00Z',
  },
  preview_only: false,
  inserted_rows: 3,
  attempt_count: 1,
  validation: counts,
  data_classification: 'imported_historical',
  disclaimer: 'Imported historical fare records with their source provenance.',
}

export const phase23Observations: FareObservations = {
  total: 1,
  limit: 25,
  offset: 0,
  items: [
    {
      observation_id: 'b0c1d2e3-1111-4444-8888-1234567890ab',
      source_provider: 'csv_upload',
      source_reference: 'REF-1',
      origin: 'Delhi',
      destination: 'Mumbai',
      airline: 'IndiGo',
      cabin_class: 'Economy',
      observed_fare: 4280,
      currency: 'INR',
      observation_timestamp_utc: '2026-11-01T06:00:00Z',
      collection_timestamp_utc: '2026-11-28T09:16:00Z',
      departure_datetime_utc: '2026-11-20T03:30:00Z',
      booking_datetime_utc: null,
      stops: 0,
      flight_duration_hours: 2.17,
      data_quality_status: 'accepted',
      provenance_metadata: { filename: 'observations.csv', source_row: 2 },
      is_live: false,
      data_classification: 'imported_historical',
      created_at: '2026-11-28T09:16:00Z',
    },
  ],
  disclaimer: 'Imported historical fare records with their source provenance.',
}

export const phase23History: FareHistory = {
  origin: 'Delhi',
  destination: 'Mumbai',
  cabin_class: null,
  points: [
    {
      observation_id: 'b0c1d2e3-1111-4444-8888-1234567890ab',
      observed_at: '2026-11-01T06:00:00Z',
      departure_datetime_utc: '2026-11-20T03:30:00Z',
      fare: 4280,
      currency: 'INR',
      airline: 'IndiGo',
      cabin_class: 'Economy',
      source_provider: 'csv_upload',
      data_quality_status: 'accepted',
      stops: 0,
    },
  ],
  monthly: [
    { period: '2026-11', observations: 1, median_fare: 4280, min_fare: 4280, max_fare: 4280 },
  ],
  summary: {
    observations: 1,
    min_fare: 4280,
    median_fare: 4280,
    max_fare: 4280,
    currency: 'INR',
    first_observed_at: '2026-11-01T06:00:00Z',
    last_observed_at: '2026-11-01T06:00:00Z',
  },
  mixed_currency: false,
  currencies: ['INR'],
  limited_to: 200,
  note: 'Aggregates are computed only from imported observations, never from model estimates.',
  data_classification: 'imported_historical',
  disclaimer: 'Imported historical fare records with their source provenance.',
}
