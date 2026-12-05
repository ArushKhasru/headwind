import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, planTrip } from '../api/client'
import type { Plan, PlanRequest } from '../api/types'

// After this long the request is probably waiting on a cold server (Render's free tier sleeps).
const SLOW_AFTER_MS = 6000

export type PlanState =
  | { status: 'idle' }
  | { status: 'loading'; slow: boolean }
  | { status: 'success'; plan: Plan }
  | { status: 'error'; message: string }

export function useTripPlan() {
  const [state, setState] = useState<PlanState>({ status: 'idle' })
  const controller = useRef<AbortController | null>(null)

  const submit = useCallback(async (trip: PlanRequest) => {
    controller.current?.abort()
    const current = new AbortController()
    controller.current = current
    setState({ status: 'loading', slow: false })
    const timer = window.setTimeout(() => {
      if (!current.signal.aborted) setState({ status: 'loading', slow: true })
    }, SLOW_AFTER_MS)

    try {
      const plan = await planTrip(trip, current.signal)
      if (!current.signal.aborted) setState({ status: 'success', plan })
    } catch (error) {
      if (current.signal.aborted) return
      const message = error instanceof ApiError ? error.message : 'Something went wrong while planning. Try again.'
      setState({ status: 'error', message })
    } finally {
      window.clearTimeout(timer)
    }
  }, [])

  /** Show a plan that did not come from the API (development samples). */
  const show = useCallback((plan: Plan) => {
    controller.current?.abort()
    setState({ status: 'success', plan })
  }, [])

  useEffect(() => () => controller.current?.abort(), [])

  return { state, submit, show }
}
