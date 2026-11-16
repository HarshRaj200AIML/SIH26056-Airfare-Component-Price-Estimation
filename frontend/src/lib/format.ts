const inr = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 0,
})

const inrPrecise = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

const integer = new Intl.NumberFormat('en-IN')

/** `₹3,391` — used for headline figures where decimals add noise. */
export function formatINR(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return inr.format(value)
}

/** `₹3,390.58` — used where the API's exact value matters. */
export function formatINRPrecise(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return inrPrecise.format(value)
}

/** Signed contribution: `+₹944` / `−₹18,601`. */
export function formatSignedINR(value: number): string {
  const sign = value > 0 ? '+' : value < 0 ? '−' : ''
  return `${sign}${inr.format(Math.abs(value))}`
}

/** Exact signed value for arithmetic displays: `+₹944.20` / `−₹18,601.12`. */
export function formatSignedINRPrecise(value: number): string {
  const sign = value > 0 ? '+' : value < 0 ? '−' : ''
  return `${sign}${inrPrecise.format(Math.abs(value))}`
}

export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return integer.format(value)
}

export function formatPercent(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return `${value.toFixed(digits)}%`
}

export function formatHours(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  const hours = Math.floor(value)
  const minutes = Math.round((value - hours) * 60)
  if (hours === 0) return `${minutes} min`
  return minutes === 0 ? `${hours} h` : `${hours} h ${minutes} min`
}

/** Stops arrive as strings (`zero|one|two_or_more`); history stores the integer form. */
export function stopLabel(value: string | number | null | undefined): string {
  const normalised = typeof value === 'number' ? value : String(value ?? '').toLowerCase()
  if (normalised === 0 || normalised === 'zero' || normalised === 'non-stop') return 'Non-stop'
  if (normalised === 1 || normalised === 'one') return '1 stop'
  if (normalised === 2 || normalised === 'two_or_more') return '2+ stops'
  return '—'
}

export function stopValueToPayload(value: number): string {
  if (value <= 0) return 'zero'
  if (value === 1) return 'one'
  return 'two_or_more'
}

const dateTime = new Intl.DateTimeFormat('en-IN', {
  dateStyle: 'medium',
  timeStyle: 'short',
})

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '—'
  return dateTime.format(date)
}

/** Short relative time for table cells; falls back to an absolute date beyond a week. */
export function formatRelative(iso: string | null | undefined): string {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '—'
  const diffMs = Date.now() - date.getTime()
  const minutes = Math.round(diffMs / 60_000)
  if (minutes < 1) return 'just now'
  if (minutes < 60) return `${minutes} min ago`
  const hours = Math.round(minutes / 60)
  if (hours < 24) return `${hours} h ago`
  const days = Math.round(hours / 24)
  if (days <= 7) return `${days} d ago`
  return formatDateTime(iso)
}

export function titleCaseSlot(slot: string | null | undefined): string {
  if (!slot) return '—'
  return slot.replace(/_/g, ' ')
}
