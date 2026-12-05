const HOUR_MS = 3_600_000

export function hoursBetween(startIso: string, endIso: string): number {
  return (Date.parse(endIso) - Date.parse(startIso)) / HOUR_MS
}

export function addHours(iso: string, hours: number): Date {
  return new Date(Date.parse(iso) + hours * HOUR_MS)
}

/** "Sat 15:00" in the viewer's time zone (or the one given, for tests). */
export function formatClock(value: string | Date, timeZone?: string): string {
  const date = typeof value === 'string' ? new Date(value) : value
  return new Intl.DateTimeFormat('en-US', {
    weekday: 'short',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
    timeZone,
  }).format(date)
}

/** "Sat 6 Dec, 15:00". */
export function formatDateTime(value: string | Date, timeZone?: string): string {
  const date = typeof value === 'string' ? new Date(value) : value
  const day = new Intl.DateTimeFormat('en-GB', { weekday: 'short', day: 'numeric', month: 'short', timeZone }).format(date)
  const time = new Intl.DateTimeFormat('en-GB', { hour: '2-digit', minute: '2-digit', hourCycle: 'h23', timeZone }).format(date)
  return `${day}, ${time}`
}

export function formatMiles(miles: number): string {
  return `${Math.round(miles).toLocaleString('en-US')} mi`
}

/** The entered or submitted departure in the viewer's time zone. */
export function formatDeparture(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ' '
  const zone = new Intl.DateTimeFormat('en-US', { timeZoneName: 'short' }).formatToParts(date).find((part) => part.type === 'timeZoneName')?.value
  return `${formatDateTime(date)} ${zone ?? ''}`.trim()
}

/** Whole pounds, optionally written with US thousands separators. */
export function parseLoadLb(input: string): number | null {
  const value = input.trim()
  if (!/^(?:\d+|\d{1,3}(?:,\d{3})+)$/.test(value)) return null
  const pounds = Number(value.replaceAll(',', ''))
  return pounds <= 80_000 ? pounds : null
}

export function formatNumber(value: number | null, digits: number, unit: string): string {
  return value === null ? '—' : `${value.toFixed(digits)} ${unit}`
}

/** "13 h 05" from seconds. */
export function formatDuration(seconds: number): string {
  const minutes = Math.round(seconds / 60)
  return `${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, '0')}`
}

/** Value for an <input type="datetime-local"> in the viewer's time zone. */
export function toLocalInputValue(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

/** ISO 8601 with the viewer's UTC offset, which the API needs. */
export function localInputToIso(value: string): string {
  const date = new Date(value)
  const offset = -date.getTimezoneOffset()
  const sign = offset >= 0 ? '+' : '-'
  const pad = (n: number) => String(Math.floor(Math.abs(n))).padStart(2, '0')
  return `${value.length === 16 ? `${value}:00` : value}${sign}${pad(offset / 60)}:${pad(offset % 60)}`
}
