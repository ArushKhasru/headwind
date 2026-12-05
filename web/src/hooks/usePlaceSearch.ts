import { useEffect, useState } from 'react'
import { searchPlaces } from '../api/client'
import type { Place } from '../api/types'

const DEBOUNCE_MS = 300
const MIN_CHARS = 3

/** Place suggestions for a typed query, debounced; older requests are cancelled. */
export function usePlaceSearch(query: string) {
  const [response, setResponse] = useState<{ query: string; results: Place[]; error: string | null } | null>(null)

  const trimmed = query.trim()
  const active = trimmed.length >= MIN_CHARS

  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    const timer = window.setTimeout(async () => {
      try {
        const results = await searchPlaces(trimmed, controller.signal)
        if (!controller.signal.aborted) setResponse({ query: trimmed, results, error: null })
      } catch (err) {
        if (controller.signal.aborted) return
        setResponse({ query: trimmed, results: [], error: err instanceof Error ? err.message : 'Search failed.' })
      }
    }, DEBOUNCE_MS)
    return () => {
      controller.abort()
      window.clearTimeout(timer)
    }
  }, [trimmed, active])

  const current = active && response?.query === trimmed ? response : null
  return { results: current?.results ?? [], loading: active && !current, error: current?.error ?? null }
}
