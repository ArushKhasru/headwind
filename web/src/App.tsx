import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import { ThemeProvider } from '@mui/material/styles'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import { lazy, Suspense, useCallback, useEffect, useState } from 'react'
import type { Place, Plan, PlanRequest } from './api/types'
import { CheckpointList } from './components/CheckpointList'
import type { SelectedCheckpoint } from './components/MapView'
import { Recommendation } from './components/Recommendation'
import { RouteTable } from './components/RouteTable'
import { TrainGraph } from './components/TrainGraph'
import { TripForm } from './components/TripForm'
import { useTripPlan } from './hooks/useTripPlan'
import { formatDeparture, hoursBetween } from './lib/format'
import { ink, railRule, railSoft, railText, railTheme, rule, theme } from './theme'

interface SamplePlan extends Plan {
  interval_miles: PlanRequest['interval_miles']
  sample: {
    origin: string
    destination: string
    origin_point: [number, number]
    destination_point: [number, number]
    synthetic_weather?: boolean
  }
}

// Development only: ?sample=calm or ?sample=storm shows a saved plan without the API.
// The condition is a build-time constant, so production bundles leave the samples out.
const loadSample = import.meta.env.DEV
  ? (name: string) => import(`./dev/sample-${name}.json`).then((m) => m.default as SamplePlan)
  : null

// MapLibre is most of the JavaScript; load it after the form and rail are on screen.
const MapView = lazy(() => import('./components/MapView').then((m) => ({ default: m.MapView })))

export default function App() {
  const { state, submit, show } = useTripPlan()
  const [trip, setTrip] = useState<PlanRequest | null>(null)
  const [editing, setEditing] = useState(false)
  const result = state.status === 'success' ? state.plan : null
  const plan = editing ? null : result
  const mobile = useMediaQuery(theme.breakpoints.down('md'))

  const [sample, setSample] = useState<SamplePlan['sample'] | null>(null)
  const [routeId, setRouteId] = useState<string | null>(null)
  const [hour, setHour] = useState(0)
  const [checkpoint, setCheckpoint] = useState<SelectedCheckpoint | null>(null)

  // A new plan resets the view: recommended route selected, cursor at departure.
  const [viewFor, setViewFor] = useState<Plan | null>(null)
  if (result !== viewFor) {
    setViewFor(result)
    setRouteId(result ? (result.recommendation.route_id ?? result.routes[0]?.id ?? null) : null)
    setHour(0)
    setCheckpoint(null)
  }

  useEffect(() => {
    const name = new URLSearchParams(window.location.search).get('sample')
    if (!loadSample || !name) return
    loadSample(name).then((data) => {
      const place = (label: string, [lat, lon]: [number, number]): Place => ({ label, lat, lon })
      setTrip({
        origin: place(data.sample.origin, data.sample.origin_point),
        destination: place(data.sample.destination, data.sample.destination_point),
        load_lb: data.load_lb,
        departure: data.departure,
        interval_miles: data.interval_miles,
      })
      setSample(data.sample)
      show(data)
    })
  }, [show])

  const selectCheckpoint = useCallback(
    (next: SelectedCheckpoint | null) => {
      setCheckpoint(next)
      if (!next || !plan) return
      const found = plan.routes.find((r) => r.id === next.routeId)?.checkpoints.find((c) => c.index === next.index)
      if (found) setHour(Math.max(0, Math.min(plan.heatmap.hours - 1, Math.round(hoursBetween(plan.departure, found.eta)))))
    },
    [plan],
  )

  const selectRoute = useCallback((id: string) => {
    setRouteId(id)
    setCheckpoint((current) => (current && current.routeId !== id ? null : current))
  }, [])

  const selectedRoute = plan?.routes.find((r) => r.id === routeId) ?? null
  const planTrip = (request: PlanRequest) => {
    setTrip(request)
    setEditing(false)
    setSample(null)
    void submit(request)
  }
  const checkpointList = selectedRoute && plan && (
    <CheckpointList
      route={selectedRoute}
      departure={plan.departure}
      inline={mobile && checkpoint?.source === 'list'}
      selectedIndex={checkpoint?.routeId === selectedRoute.id ? checkpoint.index : null}
      onSelect={(index) => selectCheckpoint({ routeId: selectedRoute.id, index, source: 'list' })}
      onClose={() => selectCheckpoint(null)}
    />
  )

  return (
    <Box
      sx={{
        minHeight: '100dvh',
        height: { md: '100dvh' },
        display: 'grid',
        gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: '400px minmax(0, 1fr)' },
        gridTemplateRows: { xs: 'auto 62vh auto auto', md: 'minmax(0, 1fr) auto' },
      }}
    >
      <ThemeProvider theme={railTheme}>
        <Box
          component="aside"
          aria-label="Trip and routes"
          sx={{
            gridRow: { md: '1 / span 2' },
            height: { md: '100dvh' },
            minHeight: 0,
            bgcolor: ink,
            color: railText,
            overflowY: { md: 'auto' },
            scrollbarColor: '#4b5d6e transparent',
            '& > section': { px: 3, py: 2.5, borderTop: `1px solid ${railRule}` },
          }}
        >
          <Box component="header" sx={{ px: 3, pt: 2.5, pb: 2 }}>
            <Typography component="h1" sx={{ fontSize: 26, fontWeight: 700, letterSpacing: '0.01em', lineHeight: 1.1 }}>
              Headwind
            </Typography>
            <Typography sx={{ fontSize: 14, color: railSoft }}>Truck routes checked against the weather they will meet</Typography>
          </Box>

          {import.meta.env.DEV && sample && (
            <Box component="section" sx={{ fontSize: 13, color: '#f3c98b' }}>
              Development sample: {sample.origin} to {sample.destination}.{' '}
              {sample.synthetic_weather
                ? 'The weather is synthetic (an invented storm and a forecast gap), not a real forecast.'
                : 'Real forecast at the time it was saved; road geometry from the OSRM demo router.'}
            </Box>
          )}

          <Box component="section" aria-label="Trip">
            {trip && (plan || state.status === 'loading') ? (
              <Box sx={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) auto', alignItems: 'start', gap: 1 }}>
                <Box>
                  <Typography sx={{ fontWeight: 600 }}>{trip.origin.label} to {trip.destination.label}</Typography>
                  <Typography sx={{ fontSize: 13, color: railSoft }}>
                    {formatDeparture(trip.departure)} · {trip.load_lb.toLocaleString('en-US')} lb · every {plan?.interval_miles ?? trip.interval_miles} mi
                  </Typography>
                </Box>
                {plan && <Button size="small" variant="outlined" onClick={() => setEditing(true)}>Edit trip</Button>}
              </Box>
            ) : (
              <TripForm trip={trip} onCancel={editing ? () => setEditing(false) : undefined} onSubmit={planTrip} />
            )}
          </Box>

          <Box component="section" aria-label="Recommendation" aria-live="polite">
            {editing
              ? <Typography sx={{ fontSize: 14, color: railSoft }}>Plan routes again to see the forecast for your changes.</Typography>
              : <Recommendation state={state} />}
          </Box>

          {plan && (
            <Box component="section" aria-label="Routes">
              <RouteTable plan={plan} selectedId={routeId} onSelect={selectRoute} />
            </Box>
          )}

          {!mobile && checkpointList && (
            <Box component="section" aria-label="Checkpoints">
              {checkpointList}
            </Box>
          )}
        </Box>
      </ThemeProvider>

      <Box component="main" aria-label="Map" sx={{ position: 'relative', minHeight: 0 }}>
        <Suspense fallback={<Box sx={{ position: 'absolute', inset: 0, bgcolor: '#e4eaef' }} aria-label="Loading map" />}>
          <MapView
            mobile={mobile}
            plan={plan}
            hour={hour}
            selectedRouteId={routeId}
            onSelectRoute={selectRoute}
            checkpoint={checkpoint}
            onSelectCheckpoint={selectCheckpoint}
          />
        </Suspense>
      </Box>

      <Box component="section" aria-label="Hour by hour" sx={{ containerType: 'inline-size', bgcolor: '#fff', borderTop: `1px solid ${rule}`, px: { xs: 2, md: 3 }, pt: 2, pb: 1.5 }}>
        <TrainGraph key={plan ? 'planned' : 'empty'} plan={plan} hour={hour} onHour={setHour} selectedRouteId={routeId} onSelectRoute={selectRoute} />
      </Box>

      {mobile && checkpointList && (
        <ThemeProvider theme={railTheme}>
          <Box component="section" aria-label="Checkpoints" sx={{ bgcolor: ink, color: railText, px: 2, py: 2.5 }}>
            {checkpointList}
          </Box>
        </ThemeProvider>
      )}
    </Box>
  )
}
