import type { Place, Plan, PlanRequest } from './types'

// Without an explicit API origin, requests use the current origin (proxied by Vite in development).
const BASE_URL = (import.meta.env.VITE_API_URL ?? '').replace(/\/$/, '')

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

/** Flattens a DRF error body ({"detail": ...} or {"field": ["msg"], ...}) into one readable line. */
export function errorMessage(body: unknown, status: number): string {
  const messages: string[] = []
  const walk = (value: unknown) => {
    if (typeof value === 'string') messages.push(value)
    else if (Array.isArray(value)) value.forEach(walk)
    else if (value && typeof value === 'object') Object.values(value).forEach(walk)
  }
  walk(body)
  if (messages.length) return messages.join(' ')
  if (status === 429) return 'Too many requests. Wait a minute and try again.'
  if (status >= 500) return 'The server had a problem. Try again in a moment.'
  return `Request failed (${status}).`
}

async function request<T>(path: string, init: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${BASE_URL}${path}`, init)
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError('Could not reach the Headwind server. Check your connection.', 0)
  }
  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) throw new ApiError(errorMessage(body, response.status), response.status)
  return body as T
}

export function planTrip(trip: PlanRequest, signal?: AbortSignal): Promise<Plan> {
  return request<Plan>('/api/trips/plan/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(trip),
    signal,
  })
}

export async function searchPlaces(query: string, signal?: AbortSignal): Promise<Place[]> {
  const params = new URLSearchParams({ q: query })
  const body = await request<{ results: Place[] }>(`/api/places/?${params}`, { signal })
  return body.results
}
