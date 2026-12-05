import Box from '@mui/material/Box'
import LinearProgress from '@mui/material/LinearProgress'
import Typography from '@mui/material/Typography'
import type { Plan } from '../api/types'
import type { PlanState } from '../hooks/useTripPlan'
import { formatDateTime, formatMiles } from '../lib/format'
import { railRule, railSoft, railText } from '../theme'
import { WarningIcon } from './icons'

function Note({ children, tone = 'plain' }: { children: React.ReactNode; tone?: 'plain' | 'warn' }) {
  return (
    <Box sx={{ display: 'flex', gap: 1, alignItems: 'flex-start', fontSize: 14, color: tone === 'warn' ? '#f3c98b' : railSoft }}>
      {tone === 'warn' && (
        <Box component="span" sx={{ flex: 'none', mt: '1px', display: 'flex' }}>
          <WarningIcon />
        </Box>
      )}
      <span>{children}</span>
    </Box>
  )
}

function Decision({ plan }: { plan: Plan }) {
  const { recommendation } = plan
  const route = plan.routes.find((r) => r.id === recommendation.route_id)
  const blocked = route?.risk?.worst_level === 'no_travel'

  return (
    <Box sx={{ display: 'grid', gap: 1 }}>
      {route ? (
        <>
          <Typography component="h2" sx={{ fontSize: 30, fontWeight: 700, lineHeight: 1.1 }}>
            {blocked ? 'No rated route is clear for travel' : `Take ${route.name}`}
          </Typography>
          <Typography sx={{ fontSize: 15, color: railText }}>
            {blocked && `${route.name} · `}{route.duration_text} · {formatMiles(route.length_miles)} · arrives {formatDateTime(route.arrival)}
          </Typography>
        </>
      ) : (
        <Typography component="h2" sx={{ fontSize: 26, fontWeight: 700, lineHeight: 1.1 }}>
          No recommendation
        </Typography>
      )}
      <Typography sx={{ fontSize: 14, color: railSoft }}>
        {recommendation.reason}
      </Typography>
      {plan.warnings.map((warning) => (
        <Note key={warning} tone="warn">
          {warning}
        </Note>
      ))}
    </Box>
  )
}

export function Recommendation({ state }: { state: PlanState }) {
  switch (state.status) {
    case 'idle':
      return (
        <Note>
          Enter a trip to get three truck routes, each checked against the forecast for the hour the truck reaches every
          checkpoint.
        </Note>
      )
    case 'loading':
      return (
        <Box sx={{ display: 'grid', gap: 1.25 }}>
          <Typography sx={{ fontSize: 18, fontWeight: 600 }}>Planning routes…</Typography>
          <LinearProgress sx={{ height: 3, borderRadius: 0, bgcolor: railRule }} />
          <Note>
            {state.slow
              ? 'Waking the server. The free host sleeps when idle, so the first plan can take up to a minute.'
              : 'Finding truck routes and reading the forecast along each one.'}
          </Note>
        </Box>
      )
    case 'error':
      return (
        <Box role="alert" sx={{ display: 'grid', gap: 0.5 }}>
          <Typography sx={{ fontSize: 18, fontWeight: 600 }}>Couldn't plan this trip</Typography>
          <Note tone="warn">{state.message}</Note>
        </Box>
      )
    case 'success':
      return <Decision plan={state.plan} />
  }
}
